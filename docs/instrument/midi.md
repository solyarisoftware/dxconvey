---
document_type: "reference"
completeness: "partial"
completeness_scope: "Channels, live events, bulk transfer and system configuration."
verification: "Implementation charts, DX7 v1.8 firmware disassembly and selected DX7II manual passages reviewed; no hardware test."
limitations: "Firmware findings apply to the inspected v1.8 ROM. DX7II findings are manual claims unless stated otherwise; neither is a test of every unit."
---

# MIDI: channels, programme changes and dumps

MIDI sends playing data, controller changes and banks of settings over a cable.
A `.syx` file contains the payload of a dump message, not a recording of notes or
channel messages. For a player, the channel and programme number determine what
responds, and a sequencer can select a voice without changing the stored bank.
The payload formats are in [`sysex-files.md`](sysex-files.md) §1–§2.

The DX7 and DX7II share MIDI's channel and SysEx structure, but their menus,
programme addressing and dump requests are not interchangeable. Machine-specific
rules are tagged where they matter; §6 summarises the later machine's additions.

## 0. The interface in two minutes (for a player)

| | a DX7 | a DX7II |
| --- | --- | --- |
| the sockets | `MIDI IN` / `OUT` / `THRU` | the same three |
| what it listens on | **one** channel, 1-16, selected in Function mode | **two**: channels A/B; Single and Dual use A only, Split permits independent A/B reception |
| when it is off the air | not possible: the channel is never "off" | stored reception value 16 is **off**; stored 0-15 mean displayed channels 1-16 |
| what a programme change selects | **voice**: 0–31 internal, 32–63 cartridge; v1.8 repeats that 64-number cycle for 64–127 | a **performance** (0–31 internal, 32–63 cartridge, repeating above 63) or a **voice** in Single, Dual or Split mode (0–63 internal, 64–127 cartridge) |
| what it can dump | voice data from the panel as SysEx; v1.8 rejects incoming dump requests | voice data plus the supplement, system set-up, micro tunings and fractional scalings; dump requests are documented |
| the panel versus the cable | the DX7 has no local-off: the keyboard always plays its own voices | `LOCAL` can be switched off, so the keyboard plays only what comes back |

The original DX7 routes MIDI through its **serial communication interface (SCI)**,
an integrated serial peripheral rather than a separate UART chip: `P23` receives,
`P24` transmits, at 31,250 baud. The same CPU generates the LFO, but the two are
separate functions (`hardware.md` §3 and §5). **[DX7 only]** for those pin names.

## 1. The channel: what each machine listens to

| | a DX7 | a DX7II |
| --- | --- | --- |
| transmitted channel | **1** on the standard DX7; inspected v1.8 resets its transmit channel to 1 | `TXCH`, 0-15 (the system set-up remembers it) |
| recognized channel | 1-16, *"memorized"* | `RXCHA` and `RXCHB`, each 0-16, where **16 is off** |
| omni | not a panel switch; mode messages are recognized | `OMNI`, on or off (on when it leaves the factory) |
| mode | default 3 (`OMNI OFF, POLY`), and it answers the mode messages | the same, through the channel mode messages |
| local | nothing to set: the keyboard always plays | `LOCAL`, on or off |
| SysEx device number | no separate device-number setting; the inspected v1.8 compares the `1n` channel nibble with the receive channel | `SCMCH` and `SCMSW` set a device number and switch for system common/SysEx messages, separate from the receive channels |
| active sensing | documented as transmitted and recognized; timeout not specified in the chart | after receipt of FE, active sensing starts; 300 ms without status or data clears reception and turns notes off |
| machine | [both] keep the same sockets and the same baud rate | [DX7II only] for the second channel, the omni and local switches, and the device number |

**Two reception channels are one MIDI input.** A DX7II answers on `RXCHA` in
Single and Dual modes. Split uses A and B; when both are set to the same channel,
the split point sends the lower part to A and the upper to B. The performance
block describes the two voices, not the MIDI channel numbers: those live in the
separate system set-up record, so a performance dump alone does not specify them
([`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5–§6).

## 2. Notes, velocity and after touch

Do not confuse a note-release event with release-velocity support:

| | a DX7 | a DX7II |
| --- | --- | --- |
| note on | `9n` with velocity **1-127** | the same |
| note off, as sent | `9n` with velocity **0** | the same |
| note off, as received | inspected firmware v1.8 handles `8n` and `9n` velocity 0; its release path does not use release velocity | `8n` and `9n` velocity 0 are documented release forms |
| the note numbers it transmits | **36-96** (its own keyboard, C1-C6) | 36-96 |
| the note numbers it receives | 1-127 in the chart | 0-127 |
| after touch | **channel only** (`Key's: x`, `Ch's: o`): one value for all the notes held | the same |
| pitch bend | chart reports 7-bit resolution; the voice sets a bend range of 0–12 semitones | min/mid/max `00`, `40`, `7F` — and *"operates with only the MSB data"* |
| machine | [both]: velocity 0 means off, channel after touch, no polyphonic after touch | [both]; the DX7II note-off evidence here is the manual, the DX7's includes v1.8 firmware |

**Firmware evidence, not a chart inference.** In the inspected DX7 v1.8 disassembly,
`MIDI_PROCESS_RECEIVED_DATA` masks the channel nibble, compares status with `0x80`,
waits for two data bytes and calls `MIDI_VOICE_REMOVE` with the stored note. A `9n`
message whose velocity is zero branches to the same release path. Release velocity
is not used by that path. An `x` in a chart's velocity/note-off row is therefore not
proof that the instrument rejects status `8n`. This is a source reading of v1.8,
not a hardware trial or certification of earlier firmware.

**After touch is a channel value on both** — one pressure for all the keys held —
which is what `controllers.md` §10 describes from the side of the voice, and why a
voice written for it responds to the whole hand rather than to the deepest finger.
The bend is the other way round: the resolution is 7 bits on both, and what the
instrument does with it (the range, the step, the four modes) is a property of the
voice, not of the message (`controllers.md` §7).

**All Notes Off and channel modes use different controllers.** In MIDI 1.0,
controller 123 (`7B`) is All Notes Off; 126 (`7E`) and 127 (`7F`) are Mono Mode On
and Poly Mode On. The original DX7 chart groups both 126 and 127 under the label
*All Notes Off*. Its inspected v1.8 firmware instead handles controller 123 by
releasing active notes, controller 126 to select mono and controller 127 to select
poly; mode changes also deactivate voices as part of their reset path. The DX7II
booklet likewise documents 126/127 as mode changes with all notes off. Treating
126/127 as an ordinary all-notes-off command without selecting a mode is therefore
not equivalent on the original firmware. Source: ajxs disassembly,
`MIDI_RX_CC_123_ALL_NOTES_OFF`, `MIDI_RX_CC_126_MODE_MONO`, and
`MIDI_RX_CC_127_MODE_POLY`; DX7II *MIDI Technical Data and Charts*, reception data.

## 3. Program change: the voice, and the performance

This is what a sequencer uses to ask for a sound, and it is the one place where the
two machines disagree about what a number *means*:

| | a DX7 | a DX7II |
| --- | --- | --- |
| transmitted | `0-63`, with the chart's caveat *"transmit if system information unavailable"* | `0-63` internal, `64-127` cartridge, according to the selected destination |
| recognized in v1.8 firmware | `0-127` on channel messages in play mode: masked to six bits, so 0–31 internal, 32–63 cartridge, 64–95 internal and 96–127 cartridge; an absent cartridge falls back to internal | `0-127`, read according to the selected play/performance mode |
| in performance mode | — (a DX7 has no performances) | `0-31` internal performances, `32-63` cartridge performances, and *"values over 63 repeat this order of selection"* |
| in Single, Dual or Split mode | — | `0-63` internal voices, `64-127` cartridge voices |
| what else it depends on | the chart documents reception as `0-127` but remarks only `32-63: cartridge`; the v1.8 dispatch closes the upper range | `PPCMOD`: 0 = transmission off, 1 = normal, 2 = programmable; the programmable buffer is a stored choice of transmitted numbers |
| machine | [both] accept programme changes on channel messages | [DX7II only] for the two destinations and the programmable transmit buffer |

No voice bank or performance bank contains the programme number a sequencer used
to select it. The system set-up can hold the DX7II's programmable transmission
numbers, but those are choices sent on the cable, not a name attached to every
performance. A conversion therefore cannot recover how a bank was addressed over
MIDI: the same number selects a voice, a performance or a cartridge entry according
to the machine and mode.

## 4. The bulk dump: what travels, and in how many messages

The framing is [`sysex-files.md`](sysex-files.md) §1.1 — `F0 43 ss ff msb lsb … cs
F7`, with the checksum a two's complement of the payload — and the block sizes are
the same document's §2. What belongs here is how the messages are *paced*:

| | a DX7 | a DX7II |
| --- | --- | --- |
| how much travels in one message | one block: a `VMEM` bank has 4,096 data bytes, framed as a **4,104-byte** MIDI message including header, byte count, checksum and EOX | the same; an All-Data dump is a *sequence* of two voice/supplement bank pairs and a performance bank. System set-up, micro tunings and fractional scalings are separate messages, not included in that sequence |
| who starts it | the sending instrument, from its panel; no incoming request in inspected v1.8 | the sending instrument, or a receiving device with a **dump request** (`F0 43 2s …`) |
| block selection | one 32-voice bank | Receive Block selects internal voices 1-32 or 33-64; this does not establish an acknowledgement/pacing protocol |
| what can refuse it | memory protection for internal voices and cartridge write protection | `PROTECT`, a mask: the internal memory, the cartridge, both, or neither |
| channel versus destination | the message carries its channel/device nibble; the receiver's current memory selection is separate | the same |
| machine | [both] sends SysEx, and the block sizes are the format's | [DX7II only] for the dump request and the block flags |

**A dump is not a backup of an instrument, it is a backup of a memory.** Master tune
is not in a voice bank; the channel it will answer to is not in a voice bank; a DX7's
fourteen function parameters are not in a voice bank at all. DX7II system configuration
lives in SYS, while the per-voice counterparts of DX7 function settings largely live
in the supplement. On a DX7 they are the *function memory*, and the interface that carries
them is a parameter change (`function-parameters.md` §1–§3). It is the same gap that
[`sysex-files.md`](sysex-files.md) §1.3 tabulates from the side of the file.

## 5. Parameter change: a voice moved while it sounds

The parameter-group encoding and rows below follow the retained Yamaha technical
booklet pp. 11 and 18–22 and the framing in `dx7ii-sysex-format.md` §1. ACED's
`0x18` is distinct from high-address VCED `0x01`; the group and low-address bits
share one byte, not two.

A **parameter change** writes one editable setting in real time. For a voice this
is the **edit buffer**, not the stored voice; a system set-up or tuning parameter
addresses its own stored configuration. The DX7II booklet lists the groups:

```
F0 43 1n addr p data … F7
addr = (g << 2) | h
```

| group `g h` | what it edits | parameters `p` | machine |
| --- | --- | --- | --- |
| `0 0` | the voice (VCED) | 0-127 | [both] |
| `0 1` | high-address voice parameters, not ACED | remaining VCED addresses | [both] |
| `6 0` | additional voice parameters (ACED), `0x18` | 0-38 and 64-73 | [DX7II only] |
| `6 1` | performance, `0x19` | 0-52 | [DX7II only] |
| `6 1` | system set-up, `0x19` | 64 onward | [DX7II only] |
| `6 0` | micro tuning | 126, three data bytes | [DX7II only] |
| `6 0` | fractional scaling | 127, four data bytes | [DX7II only] |

It is the interface a **continuous slider** can use when assigned to a voice
parameter (`controllers.md` §6), and one a computer can use to automate an edit.
A changed voice must still be stored before its bank is dumped. `dxconvey` compares
and writes files; the parameter-change stream is the separate conversion option
`dxconvey convert FILE.syx --function-params sysex`
([`function-parameters.md`](function-parameters.md) owns that translation).

The DX7II booklet also states: *"under the Supplement parameter change, DX7
function parameter change will be transmitted along with the above"*. This is a
documented accompaniment to the outgoing supplement change; the booklet passage
checked here does not specify ordering or timing for a bidirectional edit session.
**[DX7II only]**

## 6. What a DX7II adds, in one list

* a **second reception channel**. Single and dual use A; split uses A and B, or
  A for lower and B for upper when both are set to the same channel;
* `OMNI` and `LOCAL` as switches, and an independent **device number** and switch
  for system common/SysEx messages;
* **programme selection of performances**, and different number ranges depending
  on the selected destination (§3);
* the **dump request** and **block flags** (§4);
* a **system set-up record**: master tune, channels, configurable controller
  numbers, programme-change transmission mode, key on/off filter, protection mask
  and other MIDI settings (§4);
* additional parameter spaces and tuning/scaling changes (§5);
* configurable controller numbers for the two foot controllers and two continuous
  sliders, plus fixed sustain, portamento, sostenuto and soft switches
  (`controllers.md` §8);
* `PPCMOD` (off, normal, programmable) for programme-change transmission. In the
  manual, **normal** sends the same number selected on the DX and **programmable**
  sends the number stored in the program-change buffer. Separately, `MKOEFG`
  selects normal, odd or even key response; the manual recommends odd/even for
  combining MIDI instruments, without giving the complete filtering rule here.

Neither machine is a drop-in replacement for programme addressing: a DX7II can
select a performance or a voice, and its stored options affect transmission.
The original DX7's chart and firmware describe a single transmitted channel and
a different programme-change path.

## 7. What is not verified

1. **Programme changes outside v1.8's mapping.** The inspected v1.8 firmware
   wraps 64–127 over the 64-slot mapping above. The original chart stops at the
   `32-63: cartridge` remark, so earlier firmware is not certified to behave the
   same way. **[version limit]**
2. **Exact odd/even key filtering.** The DX7II manual names `MKOEFG` and describes
   its normal/odd/even settings for combining MIDI instruments, but does not give
   the complete note-filtering rule in the examined passage. **[open]**
3. **Dump requests in earlier DX7 firmware.** The DX7II's request is documented;
   the inspected v1.8 accepts SysEx substatuses 0 and 1 and rejects the request
   substatus 2. This is evidence against request support in that firmware, not a
   guarantee for every revision. **[version limit]**
4. **Transfer pacing.** Receive Block is a destination-half selector, not evidence
   of a flow-control protocol. Sender delays and any device-specific acknowledgement
   behaviour need separate documentation or measurement.
5. **The 300 ms of active sensing** is the DX7II's own number, printed in the
   booklet; whether a DX7 behaves the same way when the cable is pulled is not
   something its chart says. **[open]**

## 8. Sources

**Yamaha**

* **DX7 MIDI implementation chart** (version 1.6) **[official, transcribed]** —
  the chart-derived DX7 entries: receive channel 1–16 (*"memorized"*), mode
  *"POLY, MONO (M=1)"*, note numbers 36–96 out and 1–127 in, velocity `o 90H,v=1-127`
  and `o 90H,v=0`, channel after touch (`Key's: x`, `Ch's: o`), pitch bend with
  *"0-12 semi, 7 bit resolution"*, its ten listed control changes, programme change
  (`o 0-63` out with its caveat, `o 0-127` in with `32-63: cartridge`), System
  Exclusive, the `All Notes Off` row naming 126/127, and Active Sensing. The
  footnote *"only when master tune is selected by panel button"* belongs to
  control change 6. The channel-change rows and the grouped 126/127 label need the
  firmware distinctions in §2–§3.
  [transcription](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/manuals/dx7-midi.txt),
  listed in [`references.md`](references.md).
* **DX7II FD/D *MIDI Technical Data and Charts***, one of the Aftertouch
  supplemental booklets **[official]** — the DX7II's side: the MIDI data chart, the
  control change messages received (*"Controller numbers appear in brackets and can
  be set using the MIDI 1 button"*), the transmission requirements, the reception
  data with the **two channels and the mode each one is effective in**, the program
  change readings (*"0-31 select internal PERFORMANCE combinations … values over 63
  repeat this order of selection"*), the note-off `8n` with its velocity ignored,
  the dump request, the *"under the Supplement parameter change, DX7 function
  parameter change will be transmitted along with the above"*, the active sensing
  timeout of 300 ms, and the **system set-up parameters** (102 bytes of memory,
  `TXCH`, `RXCHA`, `RXCHB`, `OMNI`, `MCONTA`, `MCONTB`, `MCSNUM1`, `MCSNUM2`,
  `MKOEFG`, `PPCMOD`, `LOCAL`, `MTBFLG`, `MRBFLG`, `SCMCH`, `SCMSW`, `PROTECT`,
  `MSTUNE`). The owner's manual describes `PPCMOD` and `MKOEFG` under system
  setup. The booklet was read through a partial extraction; the exact message
  order for combined parameter changes remains unverified.
  [PDF](http://www.keyops.com/aftertouch/DX_Supplemental_Booklets/10_MIDI_Technical_Data_and_Charts.pdf),
  listed in [`references.md`](references.md).
* **DX7II FD/D Owner's Manual**, MIDI/system setup sections (pp. 79–83) **[official]**
  — receive A/B, transmission channel, OMNI, local, `PPCMOD` in off/normal/programmable
  modes and `MKOEFG` normal/odd/even. [PDF](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/manuals/dx7IId-man.pdf),
  also listed in [`references.md`](references.md). The odd/even passage explains a
  layered playing effect but gives no complete note-filtering rule.

**MIDI specification**

* [MIDI 1.0 Control Change Messages](https://midi.org/midi-1-0-control-change-messages)
  **[standard]** — controller 123 is All Notes Off; 126 and 127 are Mono Mode On
  and Poly Mode On. Used only to distinguish the DX7 chart's grouped wording from
  the controller assignments verified in firmware.

**Inspected firmware source**

The annotated v1.8 disassembly, pinned to commit
`b9df0c0d2500a654904ff5e9bde1276e50fe010e`, supplies the status-dispatch and
release-path evidence in §2, programme-change wrapping in §3, controller
dispatch in §2 and the absence of request handling in §7:
https://raw.githubusercontent.com/ajxs/yamaha_dx7_rom_disassembly/b9df0c0d2500a654904ff5e9bde1276e50fe010e/yamaha_dx7_rom_v1.8.asm

**This repository**

* [`sysex-files.md`](sysex-files.md) §1-§2 — the framing, the checksum, the block
  sizes and the All-Data anatomy: the payload of every message described here;
* [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §6 — the `LM  8973S_` system
  set-up record, byte by byte;
* [`function-parameters.md`](function-parameters.md) §1–§3 — what a DX7 does with the
  parameters that a DX7II has no record for, and the master tune;
* [`controllers.md`](controllers.md) §7, §8, §10, §13 — what the instrument does
  with the messages once they arrive: the bend, the control changes of a
  DX7II, after touch, the glide.
