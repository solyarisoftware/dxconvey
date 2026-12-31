---
document_type: "reference"
completeness: "partial"
completeness_scope: "Target file formats and MiniDexed bank naming."
verification: "Local export naming tests and cited third-party documentation."
limitations: "Target support is not a fresh compatibility certification; final Dexed and OPS7 trials remain open."
---

# Choosing a DX7 bank or an individual voice for your target

Choose the export your instrument or software can load: a **DX7 bank** or an
**individual voice**. A program that imports a bank may not accept a single voice
through the same menu. Hardware may need a MIDI transfer rather than a file.

For cartridge import, start with `dxconvey convert banks FILE`. Each `.syx`
bank contains 32 voices in 4,104 bytes. `dxconvey convert voices FILE` instead
writes individual files: a 163-byte VCED message, followed by a 57-byte ACED
message when a supplement is available. A receiver that accepts VCED may not
accept the pair as a file. `dxconvey` does not transmit MIDI.

For MiniDexed, the filename also matters: `dxconvey convert banks FILE --bank-id N`
adds the bank number. For experimental Dexed and OPS7 setup instructions, see
[the recipe guide](recipe.md).

The conversion itself, and what it loses, is
[`convert-requirements.md`](convert-requirements.md). What a `.syx` file can hold, byte
by byte, is [`../instrument/sysex-files.md`](../instrument/sysex-files.md).

## 1. The machines and the programs

| target | relevant format or route | filename and import notes |
| --- | --- | --- |
| DX7, TX7, TX816 | one voice, or a bank of 32 | nothing: the file goes over MIDI, and the name on disk is never read |
| DX7II, DX7II FD/D, TX802 | the same voice and bank, in DX7 mode | nothing, as above |
| FS1R | DX7 voice data, by bulk transfer | nothing |
| Dexed | DX7 banks through the cartridge loader | use a bank, not an individual file; see the [source check](other-tools.md) §3.6 |
| Plogue chipsynth OPS7 | DX7 banks | bank import and layer setup still need practical checks |
| Arturia DX7 V | **DX7 mk1** SysEx; a DX7II dump is not read — the manual says the banks *"must be from a DX7, not from one of its hybrid relatives like the TX802 or TX81Z"* (§3.2.3, p. 20) | nothing |
| Native Instruments FM8 | DX7 SysEx | nothing |
| KORG volca fm, volca fm2 | DX7 SysEx, imported | nothing: the import is a dump over MIDI, not a file |
| KORG opsix, opsix native | DX7 `.syx`, imported and **converted** to its own engine, with the maker's own caveat that the result is not the same sound | nothing |
| **MiniDexed** | **one bank of 32 voices per file**, `Format == 0x09` | **the name**: a bank number at the beginning of the file name |

Banks (`convert banks`) are the broadly useful file-import layout. Individual-voice
support depends on the target and entry point; some hardware receives individual voices
over MIDI. The table is source-derived guidance, not a fresh compatibility certification.

## 2. MiniDexed, which reads the name

MiniDexed is the Dexed engine on the bare metal of a Raspberry Pi: up to eight tone
generators, no screen, and the voices on the SD card. Its loader
(`src/sysexfileloader.cpp`) does three things, in this order.

1. It requires the file name to **begin with a number** — `<digits>_<name>.syx`, the
   `000001_filename.syx` of its *Files* page — and skips a name that does not parse,
   leaving `Invalid filename format` in the log.
2. It reads **one bank** — 4,104 bytes, `0xF0 0x43 … 0x09 … 0xF7` — and stops there: a
   file holding two banks gives the first.
3. It shows the text after the underscore on the display, and takes the number as the
   bank a MIDI Bank Select reaches.

For a two-bank source called `DUMP.syx`, choose a new output directory and
start at 7. The command and the four paths it prints are shown separately:

```bash
dxconvey -q convert banks DUMP.syx --bank-id 7 -o card
```

```text
card/000007_DUMP_1-32.syx
card/000007_DUMP_1-32.txt
card/000008_DUMP_33-64.syx
card/000008_DUMP_33-64.txt
```

(`-q` is the list of the paths written, one per line: each bank travels with its
report, so four files, and the report of the run is what the verb prints without it.)

Copy the `.syx` banks to `sysex/voice/` and keep the `.txt` reports for reference.
The six-digit range **1–999999** is a `dxconvey` filename rule, not a verified
MiniDexed capacity. Every bank number must fit: a two-bank export starting at
999999 is refused before writing. `banks` and `package` accept `--bank-id`;
`voices` and `performances` do not.

## 3. Why the number is an option and not a kind

Nothing above is about the bytes: the same 32 voices, the same report and the same
conversion go into `DUMP_1-32.syx` and into `000007_DUMP_1-32.syx`. A kind is a
different answer; this is the same answer under another name, so it is an option of
`convert` — and an option that cannot change the answer is refused rather than ignored,
which is why a run that writes no bank says so instead of numbering nothing.

## 4. Sources

* MiniDexed: `src/sysexfileloader.cpp` (`LoadBank`, `GetBankName`) and its *Files* wiki
  page, which gives the name format and the `sysex/voice/` tree —
  <https://github.com/probonopd/MiniDexed>.
* Dexed: <https://asb2m10.github.io/dexed>, and its cartridge browser.
* Plogue chipsynth OPS7: <https://www.plogue.com/products/chipsynth-ops7.html>.
* Arturia DX7 V: <https://www.arturia.com/products/software-instruments/dx7-v/overview>;
  the claim in the table is the **manual's own**, §3.2.3 *Import*, p. 20: *"The banks must
  be in the sys-ex format (.syx) and must be from a DX7, not from one of its hybrid
  relatives like the TX802 or TX81Z"* —
  <https://downloads.arturia.com/products/dx7-v/manual/dx7-v_Manual_1_0_EN.pdf>.  The same
  thing in the maker's words on its forum, in 2017: *"we only support DX7 MKI SysEx for
  now"* —
  <https://legacy-forum.arturia.com/index.php?topic=91835.0>.  The two agree, and the
  manual is the durable one: a thread can move, a shipped manual is the documentation of
  the version it was tested on.
* Native Instruments FM8: <https://www.native-instruments.com/products/fm8>.
* KORG volca fm and fm2, opsix: the maker's specifications and support pages, which
  document the DX7 SysEx import and, for the opsix, that the import converts.
* The machines: [`../instrument/sysex-files.md`](../instrument/sysex-files.md) §5, and
  the manuals it cites.
