---
document_type: "guide"
completeness: "substantial"
completeness_scope: "Installation, inspection, export and the route to target recipes."
verification: "Local installation and automated acceptance checks; see the stated runtime limits."
limitations: "Offline tests only: Linux and native Windows (local NTFS) with Python 3.14, Linux also with 3.11. macOS is not tested. Dexed and OPS7 trials remain pending."
---

# Read a dump, export voices, keep the loss register

Use `dxconvey` to inspect a DX7 or DX7II SysEx dump, export voices for a DX7 and
see which settings need separate attention. Start with `dxconvey show FILE`.
For a complete bank, `dxconvey convert banks FILE` writes the bank and a text
report beside it. Neither command sends MIDI or loads an instrument. The report
describes data transfer, not a listening test.

**Release preparation:** the first public release is planned as 0.1.0. These instructions
do not mean that a release has been published or that the public repository already
contains installable code. Installation needs a source distribution containing
`pyproject.toml` and the Python package.

## 1. Install from a source distribution

Python 3.11 or later is required; there are no runtime dependencies.
The commands below use a Linux/WSL-style shell. The isolated installation check was run
on Python 3.11.

| Offline test suite | Python |
| --- | --- |
| Linux | 3.14.6, the latest tested; 3.11.18, the oldest supported |
| Windows, native, local NTFS | 3.14.11 |

macOS is not tested. These tests do not establish how the exported voices sound in
Dexed or OPS7.

Open a terminal in the extracted source directory:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
dxconvey --version
dxconvey about
```

A source installation may need to obtain its build backend. For a previously built wheel,
`python -m pip install --no-index --no-deps PATH_TO_WHEEL` installs offline instead.

If creating the environment reports that `ensurepip` is unavailable, do not assume the
tool is broken or install it into the global environment. A Python installation with
working virtual-environment support is the normal route. If an existing `pip` exposes
`--python` in its help, it can also install into an environment created with
`python3 -m venv --without-pip .venv`; that workaround was verified with an offline wheel:

```bash
python3 -m venv --without-pip .venv
python3 -m pip --python .venv/bin/python install --no-index --no-deps PATH_TO_WHEEL
```

Use the wheel's actual path in place of `PATH_TO_WHEEL`. This installs into `.venv`, not
the global interpreter. Activate it with `. .venv/bin/activate` before running
`dxconvey`. No system package installation is performed by `dxconvey`.

## 2. Read your original file first

Keep a backup. Replace `FILE` below with the path of your `.syx` dump; quote a path that
contains spaces. Reading commands leave it unchanged.

```bash
dxconvey show FILE
dxconvey show voice FILE
```

For a bank, choose a slot from the list. These examples inspect slot 1 and show
what a DX7 voice file keeps, adapts or cannot hold:

```bash
dxconvey show voice FILE --slot 1 --sheet
dxconvey show portability FILE --slot 1
```

**[DX7II only]** If the summary lists performances, run `dxconvey show performance FILE`
to find their slots. A voice bank on its own has no performances. In that case this
command exits with status 1; it does not mean the bank is damaged.

## 3. Choose the export you need

Choose **one** command below. For a complete bank, start with `banks`.
`dxconvey convert FILE` is shorthand for `dxconvey convert banks FILE`.
Without `-o`, the output directory is named after the dump with `-dx7` appended
beside the original file. The examples below choose explicit destinations.
For a bank already in DX7 format, the voice data stays unchanged and you still get
a register. Without the DX7II supplement, the tool cannot tell which extra settings
an original DX7II voice might have used.

Use a new output directory. Existing output files are refused, not replaced.
If a later write fails, earlier complete files can remain. Check the error and
choose another new directory before retrying.
On native Windows, export to a local NTFS folder using Python 3.11.10 or later
in the 3.11 series, 3.12.4 or later in the 3.12 series, or Python 3.13+.
The destination must support hard links. For a FAT32 or exFAT drive, export to
NTFS first, then copy the completed files to the drive.

| command kind | result |
| --- | --- |
| `banks` | a DX7 bank file and report for each source bank; a bank holds 32 voices |
| `voices` | individual voice files and one register; matching names and identical exported content share a file |
| `performances` | requires a DX7II performance bank and its voices; one folder per selected performance with A in single or A and B in dual/split, plus a reconstruction register |
| `package` | a folder containing the original dump, converted banks and reports; check the contents and redistribution rights before sharing |

```bash
dxconvey convert banks FILE -o out-banks/
dxconvey convert voices FILE --slot 1 -o out-voices/
dxconvey convert performances FILE --slot 1 -o out-performance/
dxconvey convert package FILE -o out-package/
```

Replace `1` with a **voice slot** for `voices` or a **performance slot** for
`performances`. For an input made of individual voice messages, `--slot` selects
the position in the file, starting at 1. `banks` and `package` write whole banks
and do not accept `--slot`.

For `banks`, open the `.txt` beside each `.syx` bank. For `voices`, look for
`_voices.txt`. For `performances`, start with `_performances.txt` and open the
selected folder's `register.txt`. For `package`, start with `README.txt`.

**Individual files.** A voice message (VCED) is 163 bytes including framing.
**[DX7II only]** If a supplement is available, a second message (ACED) follows
in the same file, bringing it to 220 bytes. This is not a 32-voice bank.
ACED has 49 data bytes; the 35-byte packed AMEM record belongs in a bank.
Earlier 35-byte format-05 files are refused. Keep the originals and regenerate
from the source dump into a new folder.

## 4. Read the register before loading anything

The `.txt` register is part of the result, not an optional appendix:

- **Adapted** means a mapping choice was made, not that the two sounds were compared.
  For example, unequal active controller ranges can become one proposed DX7 range.
- **Not in the voice file** does not always mean impossible on the instrument. A DX7
  holds function settings separately, one set for the whole instrument.
- **Not restored by loading the voice** means additional reconstruction is needed.
  Slider assignments and tuning data do not silently travel inside a DX7 voice.
- **Stored but inactive** is not an audible loss. A B assignment in single is one example.
- **Unknown** is not a factory setting and is not a confirmed target loss. A user-memory
  tuning selector alone does not establish its pitch differences or successful reconstruction.

`exact`, `close` and `lossy` describe the data transfer, not verified acoustic equivalence.
The AMS and pitch-envelope mappings have documented limits; see
[`peg-tables.md`](peg-tables.md) and [`convert-requirements.md`](convert-requirements.md).

The default `--function-params register` records proposed separate DX7 settings.
`sysex` additionally writes parameter-change files; it does not send them. A voice
without a source supplement has unknown settings and gets no parameter-change file.
`off` writes no optional function file/table but keeps essential adaptations and unknowns.

## 5. Optional: experimental recipes for Dexed and OPS7

The export is complete without this step. Inclusion of `recipe` in 0.1 is undecided.
The following examples apply to development builds with `recipe` and a DX7II dump
containing performance slot 1 and its voices.

A recipe reads the **original DX7II source**, not the exported DX7 voice/bank file: it
needs the performance and per-voice settings that the export cannot hold.

```bash
dxconvey recipe dexed FILE --slot 1
dxconvey recipe ops7 FILE --slot 1
```

These commands print static reconstruction instructions; they do not run Dexed or OPS7.
Match each named A/B voice to its exported file and use the register to identify the
settings that still need separate configuration. The guide deliberately gives no guessed
MIDI binding, target customisation or untested substitute for a slider.

A required missing voice stops the recipe and identifies A/B and its slot. B is not
required in single. If voices exist but supplements are missing, the full sheet is marked
**Incomplete recipe**: known voices/layout remain useful, unreadable settings are omitted,
and their losses remain unknown. No factory settings are substituted in recipes.

Quiet mode is for scripts, with `-q` before the verb. It refuses incomplete controller
rows rather than inventing them. A successful full report can still describe unknowns;
exit 0 does not mean that a performance has been reconstructed or auditioned.

## 6. What still needs an instrument check

The offline checks cover file content, source identity, output safety, reporting and
static reconstruction logic. They do not establish acoustic equivalence, target MIDI
connections, host mapping, installed-plugin parameter behaviour or successful tuning setup.
Practical Dexed and OPS7 trials are pending.
No DX7 hardware verification is claimed.

For detail, continue with [`recipe.md`](recipe.md), [`targets.md`](targets.md) and the
generated [`cli.md`](cli.md). Version/publication status is defined in
[`versioning.md`](versioning.md); publication requires a separate explicit approval.
