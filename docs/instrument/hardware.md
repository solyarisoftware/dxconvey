---
document_type: "reference"
completeness: "partial"
completeness_scope: "Source-derived hardware architecture of the DX7 and DX7II."
verification: "Internal consistency and available cached manual evidence reviewed."
limitations: "Detailed service-manual chip/pin claims are attributed source readings, not independently reverified hardware measurements."
---

# DX7 and DX7II: from a key press to the audio output

A DX7 voice file carries the settings of six operators, not the keyboard response,
firmware or audio circuitry that turns those settings into sound. The DX7 and
DX7II share a voice format but use different tone-generator chips and output
circuits. Matching voice bytes alone cannot establish that they sound identical.

**[DX7II only]** A performance can layer two voices or split the keyboard.
A DX7 bank does not preserve that arrangement. Keep the original dump and
check the [performance sheet](../tool/performance-display.md) before rebuilding it.
For a side-by-side hardware comparison, go to §9.

---

## 0. The machine in two minutes

On the original DX7 the keyboard scanner times the movement between contacts.
That gives the initial velocity. Pressure after the key is down is a different
signal, after touch. The main CPU handles control data, including the LFO.
The EGS supplies envelope and frequency data to the OPS, which computes the FM
signal. A 12-bit converter and four scaling states feed the mono output (§7).

Two sentences from Yamaha hold this document up. The first is from the 1984
*DX7 Technical Analysis*, and it says where the line between the two halves of the
instrument is:

> The circuits of the DX7 are shown in their basic form in figure (1); the
> hardware consists of **two basic groups which are not synchronized to each
> other**. · Input/Read Section · FM Tone Generation Section (including MIDI,
> voice cartridge, liquid crystal display, 7 segment LED) — *DX7 Technical
> Analysis*, I. The DX7 System **[source]**

The second is from the same booklet, and it says what the main CPU is for:

> Usually, conventional keyboards use a CPU for the control of voicing data. But
> since the tone signal is converted into digital, the main CPU of the DX7
> generates or modifies **all the data needed** for the tone signal to be
> frequency modulated by itself. — *DX7 Technical Analysis*, I.2.2) **[source]**

That is why a DX7 has no LFO circuit, no key assigner chip and no filter chip: a
great deal of what a modern player assumes is hardware here is **firmware**, and
the two documents that care (`lfo.md` §8, `polyphony.md`) can only be as exact as
the firmware is documented.

**Evidence.** **[source]** identifies a documented claim; **[open]** marks an
unresolved question. A diagram can suggest a signal path without proving the
internal arithmetic. Sections 1–5 describe the original DX7 unless stated
otherwise. Do not assume its scan times or pin assignments apply to the DX7II.

---

## 1. A DX7, block by block

```
  the player             the read section                the machine

   61 keys ────┐
   break/make  │      ┌───────────────────────────┐
   /transfer   ├─────▶│ 6805S   sub CPU           │
   contacts    │      │ 64 B RAM, 1100 B mask ROM │
               │      │ 500 µs the keyboard       │
   panel       ┼─────▶│ 4.5 ms the analog inputs  │
   switches    │      │ 27 ms the panel switches  │
               │      └─────────────┬─────────────┘
   7 analog ───┘                    │ two bytes: identifier + data, over IRQ1
   inputs:                          ▼
     data entry                ┌───────────────────────────┐
     pitch bend                │ 63B03   main CPU          │
     modulation wheel          │ 128 B RAM, 16 bit timer   │
     foot controller           │ SCI ──▶ MIDI in and out   │
     breath controller         │ firmware: LFO, notes      │
     after touch               └─────────────┬─────────────┘
     battery voltage                         │ EVENT   DATA   TIME
                                             ▼
                                  ┌───────────────────────────┐
                                  │ YM21290   EGS   (master)  │
                                  │ envelope + frequency data │
                                  │ EC1-EC12, F1-F14, KON     │
                                  └─────────────┬─────────────┘
                                                │
                                                ▼
                                  ┌───────────────────────────┐
                                  │ YM21280   OPS   (slave)   │
                                  │ 6 operators × 16 notes    │
                                  │ sine table, algorithm ROM │
                                  │ feedback register         │
                                  └─────────────┬─────────────┘
                                                │ 12 bit + SF0-SF3 = ×1/2/4/8
                                                ▼
                                  ┌───────────────────────────┐
                                  │ BA9221 DAC ─▶ S&H ─▶ LPF  │──▶ out, one jack
                                  └───────────────────────────┘

  the memory the CPU reads and writes:
    ┌───────────────────────────┐
    │ RAM  3 × 2 KB CMOS,       │    1000-17FF   voices 1-32
    │ battery-backed            │    1800-1FFF   voices 1-32
    │                           │    2000-27FF   work area
    │ ROM  2 × 8 KB EPROM       │    or one 128 kbit mask ROM
    │ cartridge slot            │    8 KB EPROM ×1, or 2 KB EEPROM ×2
    └───────────────────────────┘
```

**Figure 1 — DX7 functional overview.** The scan intervals are for an idle
keyboard and panel, not latency measurements. The two voice RAM chips together
hold slots 1–32. The block diagram of the same path is figure (1) of the *DX7 Technical
Analysis*, and p. 5 of the DX7II-FD service manual for the other machine.
**[source]**

---

## 2. The two chips that matter, and the third one that is easy to forget

### 2.1 The FM tone generator: EGS master, OPS slave

The sound is made by two chips in series, and Yamaha is explicit about who
commands whom:

> The EGS is **master (main)** and the OPS is **slave (sub)**. — *DX7 Technical
> Analysis*, I.2.1) **[source]**

| chip | DX7 | DX7II, TX802 | what it does |
| --- | --- | --- | --- |
| **EGS** — *Envelope Generator for the Synthesizer* | YM21290 | YM3609 (called **EGM** in the DX7II) | receives 8 bits at a time from the CPU and produces the **envelope** and the **frequency** data: `EC1`-`EC12` (volume envelope), `F1`-`F14` (frequency) |
| **OPS** — *Operator for the Synthesizer* | YM21280 | YM2604 (**OPS2**) | performs *"FM Arithmetic Operation"* with that data and its own algorithm ROM, and sends the digital audio to the converter. *"The OPS has the equivalent of 16 notes polyphonic, and can simulate as many as 6 oscillators per note"* |

Both quotations are from the *DX7 Technical Analysis* (I.2, I.2.1); the DX7II pair
is the pair of chips photographed on a DX7II-FD mainboard and labelled *"YM2604 =
OPSII (Operator-S) and YM3609 = Envelope Generator"* by studiorepair, and it is
the pair the SDIY wiki lists for the DX7II and the TX802. **[source]**

Two consequences worth stating, because our parameter documents depend on them:

* **the envelope is not in the OPS.** `envelope-generator.md` describes four rates
  and four levels and the chip that draws them: that chip is the EGS, and its
  internal registers are where our numbers go. The service manual lists the EGS's
  internal buffers by name — *rate/level*, *output level*, *frequency*, *rate
  scaling*, *key event*, *modulation sensitivity*, *envelope modulation*,
  *detune*, *pitch modulation*, *pitch ratio* — which is a good map of what a DX7
  voice actually programs, and of why `envelope-generator.md` §3.1 finds
  *"the same law in other silicon"* across the two machines;
* **the algorithm is in the OPS.** `dx7-algorithms.md` and `feedback.md` describe
  the routing of the six operators and the one closed loop: that is the OPS's
  algorithm ROM and feedback register, addressed by the algorithm number and the
  feedback level the CPU sends when a voice is chosen (§3). The two chips being
  different silicon between the machines is the reason behind the *"what a DX7II →
  DX7 move changes"* sections of `dx7-algorithms.md`.

### 2.2 The read section has its own CPU **[both]**

A DX7 does not scan its own keyboard with the CPU that thinks about voices. A
second, small and completely separate CPU does it:

> 1) **Sub CPU (6805S).** This CPU is a microcomputer unit that has: a 64 byte RAM
> (for stack and work area), a 1100 byte ROM (mask ROM, prepared by IC maker),
> I/O ports, a timer. These features are integrated internally, **there is no
> external ROM nor RAM.** — *DX7 Technical Analysis*, I.1.1) **[source]**

For the DX7, Yamaha specifies scan cycles of 500 µs for the keyboard, 4.5 ms
for external terminals and 27 ms for panel switches **when the keyboard and
panel are untouched** (*DX7 Technical Analysis*, p. 2). The scanner sends
each event to the main CPU as **two bytes** —
*"Byte 1: Data Identifier … Byte 2: Data (actual data of the value or magnitude
of a control, etc.)"* — over interrupt line `IRQ1`, with an `ACCEPT`/`BUSY`
handshake in which the main CPU pulls lines low to say *received, send the next
one*. The identifiers are documented: `90H` data entry, `91H` pitch bender, `92H`
modulation wheel, `93H` foot controller, `94H` breath controller, `95H` after
touch, `96H` battery, `98H`/`99H` a panel switch on and off, and the note code of
the key in byte 1 of a key event. **[source]**

Why it matters for us: **the two halves of a DX7 are not synchronized**, and the
numbers of `controllers.md` are the numbers of a *scanning* chip, not of a
continuous measurement. That is also why the seven analog inputs include the
**battery voltage** (§6) and why the after touch shares its converter with the
modulation wheel: it is one 8-bit ADC, multiplexed.

---

## 3. Three kinds of data: EVENT, DATA, TIME

The booklet's own classification of what the main CPU sends to the two sound
chips. It is quoted here in full because it is the shortest correct description of
the whole instrument, and because it is the map of this folder:

> When we consider their nature and content, we can divide them up into 3 types of
> data: **EVENT · DATA · TIME** … Do not confuse them with terms used in a more
> general sense.
>
> * **EVENT**: This data changes while the instrument is being played, and is sent
>   to the EGS. For example: key codes, Key ON/OFF, Initial Touch, Transposition,
>   Pitch EG etc.
> * **DATA**: This data does not need to change while the instrument is played. It
>   is fixed data. When the voice button is chosen, this data is sent to be
>   registered in the internal registers of the EGS and OPS. For example: a EG-RATE,
>   EG-LEVEL, DETUNE, COARSE, FINE, ALGORITHM, FEED BACK LEVEL, etc.
> * **TIME**: This data must be transmitted to the EGS **periodically** while event
>   data is being generated. For example: LFO, BREATH CONTROL, PITCH BEND wheel,
>   etc. — *DX7 Technical Analysis*, I.3.1) **[source]**

| kind | when it is sent | who receives it | our parameters that live here | our documents |
| --- | --- | --- | --- | --- |
| **EVENT** | on every key | EGS | key code and key ON/OFF, velocity (*initial touch*), transpose, pitch EG levels | `operators.md` §6.2, `envelope-generator.md` §7 |
| **DATA** | once, when a voice is selected | EGS' and OPS' internal registers | EG rates and levels, detune, coarse and fine ratio, key scaling, `AMS`, **algorithm**, **feedback level** | `envelope-generator.md`, `dx7-algorithms.md`, `feedback.md`, `keyboard-level-scaling.md`, `operators.md` |
| **TIME** | periodically, while anything sounds | EGS | LFO (waveform and depth, computed by the CPU), breath control, pitch bend, the wheel, the foot controller, after touch | `lfo.md`, `controllers.md` |

The table is the reason `lfo.md` §8 is a list of *open* points rather than a table
of numbers: the LFO is a `TIME` datum **computed in software by the main CPU** and
handed to the EGS, so its delay and its speed are firmware choices:

> The Main CPU: 63B03, is a microcomputing unit that includes: a 128 byte RAM,
> 13 I/O ports, a 16 bit timer, SCI (Serial Communication Interface). There is
> **NO circuit anywhere in the unit for the generation of LFO** … Using the data in
> the work area, I generate LFO **ALL BY MYSELF**! — *DX7 Technical Analysis*,
> I.2.2) **[source]** (the second sentence is the cartoon in the margin, printed
> beside the text)

The CPU model of the DX7 — 63B03 in Yamaha's own booklet, *"a Hitachi HD63B03RP
CPU"* in the firmware disassembly that names it — is what any statement about the
DX7's software is ultimately checked against. **[source]**

---

## 4. From a key contact to a note number

The DX7's keyboard is scanned, and its velocity is a **time**, not a pressure:

> **The time it takes for the transfer contact to connect with the make contact
> after separating from the break contact is recorded by the sub-CPU timer. This
> value is the Touch data.** The key ON signal is generated when the transfer
> contact connects with the make contact, and the key OFF signal is generated when
> the transfer contact connects with the break contact. — *DX7 & DX9 Service
> Manual*, DX7 Circuit Description §2 **[source]**

Each key has three contact states, the notes of an octave are scanned
simultaneously (13 notes per octave per scan line, the octave selected by `B0`-`B2`
through a decoder). The scanner's **internal initial-touch code** runs from
`01H` (strongest) to `7FH` (weakest), with `00H` meaning key off (*DX7 Technical
Analysis*, identifier table). This is not the MIDI Note On velocity scale:
a larger nonzero MIDI velocity indicates a stronger attack. **[source]**

Two things follow, and both of them are visible in our documents:

* **velocity is one number per key event**, taken *before* the note sounds, which
  is why [`key-velocity.md`](key-velocity.md) has to describe it as a per-operator
  amount applied to the level rather than as a signal that moves while the note
  is held: nothing in the machine keeps measuring it;
* **Channel capacity and note allocation are different questions.** The DX7
  OPS has sixteen note channels. A new note can require reassignment once all
  available channels are occupied. On a DX7II the result is printed in the service
  manual's specification, *"Simultaneous Note Output (Reverse priority) … 2-voice:
  8 notes (Dual play)"*, which is where `polyphony.md` gets the stealing rule.
  **[source]** Which of the two CPUs answers *"which note is stolen"* on a DX7 is
  **[open]**: the booklet describes the data, not the allocation policy, and the
  firmware disassembly of the reference list is the way to settle it.

---

## 5. The player's inputs, at the pin

The table describes the **original DX7**. The source is Yamaha's *DX7 Technical
Analysis*. For the musical response, see [controllers](controllers.md).

| input | how the DX7 reads it | source |
| --- | --- | --- |
| keys | the sub CPU times the interval between break and make; idle scan cycle 500 µs | pp. 2, 14; §4 above |
| seven analog inputs | one multiplexed 8-bit ADC, `M58990P-1`: data entry, pitch bend, modulation wheel, foot controller, breath controller, after touch, battery voltage | identifier table and A/D converter operation, pp. 12–14 |
| panel switches | scanned by the sub CPU; idle cycle 27 ms | p. 2 |
| sustain and portamento foot switches | active-low inputs on the peripheral interface (PPI), separate from the key scan | pp. 39–40 |
| MIDI | main CPU serial communication interface (SCI): `P23` receive, `P24` transmit, 250 kHz ÷ 8 = 31,250 baud | III.5 |

Two details of this table are worth a sentence each.

**The after touch is an ADC channel, on a chip shared with the wheel** — which is
why Yamaha's own diagnostics can say *"the sound from the keyboard can be heard,
but after touch is not effective"* when the converter is in trouble, and why
`controllers.md` §15 has a list of things to verify rather than a table of curves:
nothing in the instrument measures pressure anywhere else. **[source]**

**The scanner and MIDI use different interrupts.** The scanner signals the
DX7 main CPU through external `IRQ1`. Incoming MIDI on the SCI uses internal
`IRQ2`, which has lower priority (*DX7 Technical Analysis*, III.5). **[source]**

At 31,250 bits per second, a 4,104-byte bank takes at least 1.31 seconds on
standard MIDI (10 serial bits per byte). That is transmission time, not a
measurement of how long the instrument remains busy.

---

## 6. Memory, and the battery

### 6.1 DX7: two voice RAM chips and one work RAM chip

| what | where | size | tag | source |
| --- | --- | --- | --- | --- |
| internal voice memory | `1000H`-`17FFH` and `1800H`-`1FFFH`, two CMOS RAM chips | 2 × 2 KB = the 32 voices at 128 bytes each | — | *DX7 Technical Analysis*, pp. 33–34 |
| work area | `2000H`-`27FFH`, the third RAM chip (IC21) | 2 KB: the edit buffer, the CPU's stack, and the LFO the CPU writes there | — | same |
| all three | *"For the RAM, three chips of 16Kbit (2Kbyte) CMOS IC are used. **It is backed up with a battery** so that even if the power is turned off the memorized data are preserved."* | 6 KB | — | *DX7 Technical Analysis*, p. 33 |
| program | two 8 KB EPROMs, or one 128 kbit mask ROM from serial number #2661 | 16 KB in either configuration (`C000H`–`FFFFH`) | — | *DX7 Technical Analysis*, pp. 31–33 |
| the battery itself | backup supply for RAM; its voltage is also monitored through the ADC | — | — | booklet I.1.3) |

That last row is the one a player should remember: **the voices live in RAM kept
alive by a battery**. If it fails, stored voices can be lost when power is off.
Save a bank dump before servicing the instrument. Yamaha built the escape hatch into the instrument: the voice
cartridge (§6.2) and the bulk dump (`sysex-files.md`).

### 6.2 DX7: the cartridge, in two kinds

The slot takes two electrically different kinds of cartridge, and the difference is
what a 1983 owner had to know:

> There are 2 types of cartridges: **64 Kbit (8 Kbyte) EPROM × 1** … **16 Kbit
> (2 Kbyte) EEPROM × 2**. The EPROM is the same type that is used within the DX7,
> the EEPROM … does not require the high voltage that EPROMs require for writing
> operations … The EEPROM can be used as a sort of protected RAM, but it is
> different from a conventional RAM in the following ways: **10 msec is needed for
> a one byte write cycle. The maker guarantees the unit for 10,000 writing
> operations.** — *DX7 Technical Analysis*, cartridge interface operation, p. 40 **[source]**

The cartridge window (`4000H`–`47FFH` and `4800H`–`4FFFH`) and internal
voice memory (`1000H`–`1FFFH`) are **different address ranges of equal size**.
Each spans 4,096 bytes. A bank dump adds MIDI framing and a checksum; it is
not a raw image of the cartridge hardware. The CPU senses two status bits before it talks to the cartridge, named
`CI` (*cartridge input*) and `PROT` (*protect*) — the hardware of the
write-protect switch. **[source]**

### 6.3 DX7II: a lithium battery, a bigger memory, and a disk **[DX7II only]**

The DX7II's own numbers are the ones these files carry — 64 voices, 32
performances, two user micro tunings, one system set-up — and the service manual's
specification says *"This product uses a lithium battery for memory back-up"*. The
storage media are three, and Yamaha's *Memory Management* booklet lists them by
name: *Disk, Cartridge, Internal (RAM)*. The slot takes a **RAM or ROM cartridge**
(the optional **RAM4** is the one the manual names) and on the **FD** there is a
floppy disk drive, *"the only difference"* from the D. **[source]**

For a conversion this is the part that matters:

| storage | what it holds | in our documents |
| --- | --- | --- |
| internal RAM, battery-backed | 64 voices in two banks of 32 (**A** and **B**), 32 performances, 2 user micro tunings, 1 system set-up | `sysex-files.md` §2 and §8, `dx7ii-sysex-format.md` |
| cartridge (RAM4 or ROM) | voice/performance blocks of 64 voices and 32 performances, and — *"Using a RAM cartridge, it is also possible to store up to **63** Micro Tuning Memories"* (owner's manual) | `microtuning.md`, `sysex-files.md` §8 |
| disk (FD only) | the same again, on a 3.5" floppy: *"the only difference"* from the D, in the words of the *Memory Management* booklet | not read by this tool |

The **battery** is why a `.syx` file of a bank is worth keeping at all: a DX7II
keeps its voices in a lithium-backed RAM, and the dump is what survives it.
**[source]**

---

## 7. The audio path: DX7 scaling and DX7II stereo output

The OPS does not hand the converter one integer. It hands it a number **and a
shift**, and the shift is done inside the OPS:

> The 12 bits of digital data fed from the OPS is input to the DAC IC42 … the
> maximum output current … is determined by the current fed to the pin 14 of the
> DAC … **SF0 (logic level 0) … no shifting was carried out within the OPS
> regarding the data input to the DAC. SF1 … one bit shift left … (or the data
> was multiplied by 2). SF2 … 2 bits … (×4). SF3 … 3 bits … (×8).** — *DX7 Technical
> Analysis*, pp. 55–56 **[source]**

So a `BA9221` twelve-bit converter uses four scaling states: ×1, ×2, ×4, ×8.
That enumeration does not establish a physical three-bit exponent encoding. That is how a 1983 instrument gets
a dynamic range a plain 12-bit converter would not give, and it is the last place
the *level* of a voice is decided — after the OPS, which has already applied the
envelope, the algorithm's sums and the operator levels of `operators.md` §5. Then
sample and hold, then the low pass filter that removes the sampling frequency:

> It is only after passing through the LPF that the sampling frequency is filtered
> out, and the pure analog signal is gained. — *DX7 Technical Analysis*, I.3.2)
> **[source]**

A DX7 is therefore **mono, one output jack, one converter path**. A DX7II has
**two output jacks** — the service manual names them *"Output A / MIX-B"*, and the
owner's manual's pan chapter says that *"Pan Modes are operative only if you are
using both of the DX's audio output jacks"* (`panning.md` §1). **[source]**

**[DX7II only]** The service manual's *LSI Data Table* (p. 24) lists a 16-bit
OPS-II data bus (`DA1`–`DA16`) and two sample-and-hold control signals (`SH1`,
`SH2`). The block diagram (p. 5) and parts list show one `PCM54HP` audio DAC
and two output paths. The control signals are not themselves audio outputs.

This arrangement suggests time-multiplexed audio with digital panning before
conversion. It does not establish the exact pan calculation inside the chips.
`dxconvey` reads performance settings, not measured output levels.

---

## 8. The DX7II, block by block

The same picture with the other machine's parts in it. The *shape* is unchanged —
*a keyboard scanning chip, one CPU, two sound LSIs, one converter path* — because
the DX7II retains sixteen six-operator note channels, with larger memory and support
for two voice definitions; Dual uses two tone channels per played key:

```
   61 keys ──┐
   two       │   ┌────────────────────┐              ┌───────────────────────────┐
   sliders   ├──▶│ CPU                │              │ YM3609   EGM              │
   (CS1,CS2) │   │ HD63B03YP, 8 MHz   │  EVENT /     │ envelope + frequency      │
             │   │                    │  DATA / TIME │ (counterpart of the EGS)  │
   panel     ┼──▶│ 64 voices in 2     │ ────────────▶└────────────┬──────────────┘
   switches  │   │ banks, 32 perform- │                           │
             │   │ ances, 2 micro     │                           ▼
   controls ─┘   │ tunings, 1 set-up  │              ┌───────────────────────────┐
   including     │ 2 × TC5564, 16 KB  │              │ YM2604   OPS2             │
   after touch   └──┬──────────┬──────┘              │ 16 notes × 6 operators    │
                    │          │                     │ digital audio data,      │
                    │          │                     │ SH1/SH2 control signals  │
              MIDI in/out      │                     └────────────┬──────────────┘
              + THRU           │                                  │
                          ┌────┴─────┐                ┌───────────┴───────────┐
                          │ cartridge│                │ PCM54HP (16 bit), one │
                          │ RAM4/ROM │                │ SH1/SH2 → 2 channels  │
                          ├──────────┤                └─────┬───────────┬─────┘
                          │ floppy   │                      │           │
                          │ (FD only)│                  OUTPUT A     MIX-B
                          └──────────┘                 (pan needs both)
```

**Figure 2 — DX7II FD functional overview.** The input scanner is omitted.
Sources: the chip pair from
the studiorepair photographs and the SDIY wiki, the CPU (`HD63B03YP`, 8 MHz), the
two SRAMs (`2 × TC5564` = 16 KB, battery-backed) and the single converter
(`PCM54HP`) from the service manual's *LSI Data Table* (p. 23-25) and electrical
parts list (p. 29-30), the two channels from the OPS-II's `SH1`/`SH2` (p. 24), and
the output paths from the *Block Diagram* (p. 5). The DX7 data categories
are used for comparison, not as a pin-level specification.

---

## 9. The two machines side by side

| | **DX7** | **DX7II FD/D** | tag | source |
| --- | --- | --- | --- | --- |
| keyboard scanner | 6805S, idle scan cycles 500 µs / 4.5 ms / 27 ms | separate sub CPU; scan intervals not established here | `[both]` | booklet I.1; owner's manual, *CS* |
| main CPU | 63B03 (HD63B03RP), 128 B RAM, SCI | HD63B03YP (`XA444001`), 8 MHz, 64 pins; the sub CPU is the same `HD6805S1A33P` | `[both]` | booklet I.2.2; ajxs; service manual, *LSI Data Table* p. 23 |
| envelope and frequency | YM21290 EGS | YM3609 EGM | `[DX7II only]` | booklet; studiorepair |
| FM operators | YM21280 OPS | YM2604 OPS2 | `[DX7II only]` | booklet; studiorepair |
| notes | 16 | 16 single, 8 dual, 8 + 8 split (poly mode, no unison) | `[both]` | booklet; service manual spec |
| voices and performances | 32 voices, no performance layer | 64 voices in two banks, 32 performances | `[DX7II only]` | service manual; `performance-display.md` |
| memory | 3 × 2 KB battery-backed CMOS RAM + 16 KB program ROM | 2 × `TC5564PL-15` SRAM = **16 KB**, lithium battery; EPROM `973V100` | `[DX7II only]` | *DX7 Technical Analysis*, pp. 31–34; service manual, electrical parts list p. 30 |
| cartridge | 8 KB EPROM ×1 or 2 KB EEPROM ×2, `4000H`/`4800H` | RAM or ROM cartridge (RAM4), same slot idea | | *DX7 Technical Analysis*, p. 40; *Memory Management* |
| disk | none | floppy on the FD only | `[DX7II only]` | *Memory Management* |
| converter | 12 bit + four scaling states (×1, ×2, ×4, ×8), mono | **one** `PCM54HP` 16 bit, two sample-and-hold controls (`SH1`/`SH2`) | `[DX7II only]` | *DX7 Technical Analysis*, pp. 55–56; service manual, *Block Diagram* p. 5 and *LSI Data Table* p. 24 |
| LFO | one per instrument, computed in firmware | single (shared) or multi (one per tone channel) | `[DX7II only]` | booklet I.2.2; `lfo.md` §6 |
| after touch | one ADC channel, shared | shared pressure, with `AT` settings per voice in the supplement | `[DX7II only]` | booklet I.1.3; `controllers.md` §2 |

**Stored voices and simultaneous notes are different counts.** The DX7II
stores twice as many voices as the DX7 but still has sixteen tone channels.
In dual mode, each key needs two of them. See [polyphony](polyphony.md).

---

## 10. What the machine does not have

* **No dedicated DX7 LFO circuit.** The main CPU generates the waveform (§3).
  This does not validate the numerical model in `lfo.md`.
* **No programmable subtractive filter in the voice.** A modulator envelope
  can change brightness over time. The output low-pass filter (§7) has a
  different job.
* **No freely assignable modulation matrix.** Controller destinations and
  operator sensitivities are separate settings (`controllers.md`).
* **No per-note keyboard after touch.** Pressure is shared across the keyboard.
* **No permanent storage in unpowered internal voice RAM.** Backup power
  preserves it when switched off. The DX7 EEPROM cartridge described in §6.2
  retains its contents without a battery.

---

## 11. Where each document of this folder attaches

The map of the folder, from the silicon outwards. Nothing here is invented for the
occasion: every row is the block the other document already names.

| block | document |
| --- | --- |
| the OPS' algorithm ROM, its two modulation buses and its feedback register | `dx7-algorithms.md`, `feedback.md` |
| one operator inside the OPS: phase accumulator, sine table, level in the log domain | `operators.md` §1-§2 |
| the EGS' rate/level, output level and rate scaling buffers | `envelope-generator.md` §9 (point 10) and §11, both from the DX7 service manual; §7 for what a DX7II's EGM adds |
| the EGS as a *key event* consumer: the keyboard, its 500 µs scan and the contact timing | `operators.md` §6.2, `keyboard-level-scaling.md` |
| the CPU's firmware LFO, written into the work RAM as `TIME` data | §3 here, and `lfo.md` §8 for what is still open |
| the seven ADC channels, the panel scan, the two foot switches and the SCI | `controllers.md` §2, §5, §8 |
| the OPS' sixteen note channels, and whoever fills them | `polyphony.md` |
| the second voice of a DX7II, its two output jacks and the pan before the converter | `panning.md`, `performance-display.md` |
| the memory a dump came from, and the shapes it can take | `sysex-files.md`, `dx7ii-sysex-format.md` |
| the two micro tunings and the fractional scaling that live in that memory | `microtuning.md`, `keyboard-level-scaling.md` §7 |
| the hardware facts themselves, and where each was read | this document, and `references.md` |

---

## 12. What is not verified

* The chip/pin and pan-path descriptions in §7–§9 are attributed service-manual
  readings, not newly verified measurements. The reported source pages are named
  there; SysEx bytes alone cannot establish those hardware facts.
* **the DX7's note allocation policy** (§4): Yamaha's booklet describes the data
  that flows, not who decides which of the sixteen channels is dropped. The
  firmware disassembly of the reference list is the way to answer it, and
  `polyphony.md`'s numbers are the DX7II specification, not a measurement;
* **whether the two machines draw the envelope with the same law in the two
  different chip pairs** — see `envelope-generator.md` §5.2.
  A chip identification is not a comparative timing measurement;
* **nothing here is measured on a real instrument by us.** Every quotation is from
  Yamaha's own documentation, and every claim about a photograph is a claim about a
  photograph. The attributed service-manual facts above are not hardware experiments.

---

## 13. Sources

**Yamaha's own documentation**

* **DX7 Technical Analysis** (Nippon Gakki, 1984, 90 pages) — the two sections, the
  sub CPU and its scan times, the main CPU and the three kinds of data, the EGS and
  the OPS, the A/D converter and its seven inputs, the MIDI path through the SCI.
  [Scan](https://archive.org/details/yamaha-dx-7-technical-analysis) and
  [searchable OCR](https://archive.org/download/yamaha-dx-7-technical-analysis/Yamaha_DX7_Technical_Analysis_djvu.txt).
  Page numbers refer to the booklet. Check the scan for ambiguous OCR symbols.
  **[official, scanned]**
* **DX7 & DX9 Service Manual** — the sub CPU's terminals, the keyboard and panel
  scan circuits, the EGS block diagram, the memory map with the RAM chips and the
  battery, the cartridge interface, the `BA9221` converter and its shift data, the
  foot switch ports, the 250 kHz clock.
  [PDF](https://manuals.fdiskc.com/flat/Yamaha%20DX-7%20&%20DX-9%20Service%20Manual.pdf).
  **[official]**
* **DX7II-FD Service Manual** — the block diagram (p. 5), the LSI data table
  (p. 23), the IC block diagram (p. 26-28), the lithium battery, the RAM/ROM
  cartridge slot, the stereo outputs, the floppy drive, and the *"Reverse priority"*
  of the note stealing.
  [PDF](https://www.synthxl.com/wp-content/uploads/2018/02/Yamaha-DX-7-II-FD-Service-Manual.pdf).
  **[official]**
* **Memory Management**, the DX7II supplemental booklet — the three media (disk,
  cartridge, internal RAM) and what each holds.
  [PDF](http://www.keyops.com/aftertouch/DX_Supplemental_Booklets/03_Memory_Management_%28DXII%29.pdf)
  **[official]**
* **DX7II FD/D Owner's Manual** — the pan modes and the rule that they need both
  audio output jacks. Cited in full in `references.md` and in `panning.md` §1.
  **[official]**

**The chips, from outside Yamaha**

* studiorepair, *Yamaha DX7II-FD ASICs*: the photograph that names `YM2604 =
  OPSII` and `YM3609 = Envelope Generator` on a real mainboard. **[photo,
  labelled]**
* [SDIY wiki, *Yamaha FM sound chips*](https://sdiy.info/wiki/Yamaha_FM_sound_chips):
  which chip went into which instrument. **[community, catalogue]**
* [PCM54HP datasheet](https://www.yic-electronics.com/datasheet/92/PCM54HP.pdf):
  the 16-bit converter the DX7II's block diagram names. **[component datasheet]**
* [ajxs, *dx7_rom_disassembly*](https://github.com/ajxs/yamaha_dx7_rom_disassembly):
  the main CPU named as *"a Hitachi HD63B03RP"*, and the firmware that §3's
  software claims can be checked against. **[analysis]**

The complete list of sources of this folder, with what each one gives, is
`references.md` — this section repeats only the ones a statement above rests on.

---

## See also

* `sysex-files.md` — what a `.syx` file is, and which shapes exist: the *files*
  this hardware writes and reads;
* `dx7ii-sysex-format.md` — the bytes inside those files, with the block diagrams
  of the twelve data types;
* `dx7-voice-as-pivot.md` — the same story from the data side: one 128-byte record
  that every machine of the family speaks;
* `operators.md`, `envelope-generator.md`, `lfo.md`, `feedback.md`,
  `keyboard-level-scaling.md`, `controllers.md`, `polyphony.md`, `panning.md` — the
  blocks of Figure 1 and Figure 2, one document each;
* `references.md` — every source, with links, licences and what each one gives.
