---
document_type: "guide"
completeness: "substantial"
completeness_scope: "Search vocabulary, matching, output and exclusions."
verification: "Local search implementation and regression tests."
limitations: "Voice classification is model-based; performances are not searched."
---

# `search`: find a voice across DX7 and DX7II dumps

Use `search` to find the file and slot of a voice without opening each bank.
Start with part of a name you remember, or try a sound type and narrow the results
by behaviour. Sound type and behaviour are experimental estimates from voice
parameters, not listening results. The command does not change your files.

```bash
dxconvey search DIR --name vibe
dxconvey search DIR --type mallet --name vibe
dxconvey show voice FILE --slot N --sheet
```

Replace `DIR` with a directory or list several files and directories. Each directory
contributes its immediate `*.syx` files, not subdirectories. For the last command,
replace `FILE` with the matching file's path and `N` with the slot in its row.
Use `show counts` instead for an inventory by file.

## 1. The three criteria, and the words they take

Without filters, `search` lists all eligible voices. Only `--name` accepts free text.

| criterion | what it takes | where the words are printed |
| --- | --- | --- |
| `--type TYPE` | one of the **17 tags** or one of the **8 coarse words**, exactly as `show voice --type` takes them (a tag wins over a category of the same name) | `instrument sound-type` |
| `--name TEXT` | a piece of the name, case insensitive | the rows themselves |
| `--sound WORD` | one word of the **14 behaviour axes** (`decaying`, `inharmonic`, `swell`, `drift`; quote multiword values such as `--sound "very bright"`) | `instrument behaviour` |

* **Different filters must all match.** Repeat `--sound` to require every word,
  or `--type` to accept any listed type. Supply `--name` once: if repeated, only
  the last value is used;
* **a word can belong to two axes**: `static` belongs to both `lfo_motion` and `timbre`.  A hit in either axis is a hit — the criteria are the
  reader's, not the table's;
* **a word outside the vocabulary is a mistake in the command line** (exit 2, with the
  sheet that prints the words), and **no hit is an answer** (exit 1, with the query and the
  number of dumps it was asked of).

## 2. The answer

One row per hit: **the file, the slot, the name, the tag, the algorithm**.
The summary counts distinct matching paths. Rows normally show just the filename.
If matching files share a name, both normal and quiet rows include enough parent
directories to tell them apart. These labels can be shorter than the source path:
use the original path for `show voice`. `Hit.bundle.path` retains that path.



```bash
dxconvey search DIR --type mallet
dxconvey search DIR --sound "very bright" --sound swell
```

* the file column is as wide as the longest name **in that answer**, because the names of
  a collection carry spaces (`my sounds.syx`) and are not cut: a row is cut by
  column, and a script that wants the fields reads `search.Hit` through the module;
* `-q` prints the same rows **without** the summary line;
* the row drops what a search does not ask — the carriers, the release rate, the
  portability of the conversion. Those are facts about *one voice*, available through
  `show voice FILE --slot N --sheet` after resolving the source path;
* an initialised voice is skipped if its supplement is absent or also initialised.
  This does not exclude named presets just because they come from a factory bank;
* a voice with **no sounding carriers** (all routed carriers have output level 0) remains
  a hit without sonic criteria and with a matching `--name`. Its row keeps the algorithm
  and prints `-` for the unavailable sound type. It cannot match `--type` or `--sound`:
  no behaviour or sound type is measured for it. `show voice` explains the absence.

## 3. What it does not do

* **it does not print sheets.**  A search that drew a sheet per hit would draw thirty.
  There is no `--verbose` and no `--details`: a hit has a place, and the sheet is one
  command away (`show voice FILE --slot N --sheet`);
* **it does not write anything**, and it takes no `--slot`: slots are how a file is
  addressed, and a query already answers with them (`--name` in `show voice` is that
  filter, on one file);
* **it does not search performances.** **[DX7II only]** Check `show performance FILE
  --slot N --sheet` for the active voices: A in single, A and B in dual or split.
  Here `N` is a performance slot, not the voice slot returned by `search`;
* **a missing path stops the command** (exit 2). An existing dump rejected as
  unreadable is reported on stderr and skipped. Matches in other dumps still
  give exit 0, so check stderr before treating the search as complete.

## 4. Where the code is

| file | what |
| --- | --- |
| `dxconvey/search.py` | the criteria (`Criteria`, `make`), the words of the axes (`SOUND_WORDS`), the match, and the rows (`Hit`, `hits`, `render`) |
| `dxconvey/cli.py` | the verb, its options and its refusals (`cmd_search`) |
| `tests/test_search.py` | regression coverage: the address in every row, the vocabulary equal to the sheets' (a count compared with `-q show voice --type`, file by file), the AND, the word of two axes, both refusals, the width, and `-q` |

The whole vocabulary comes from the taxonomy's data: a word added to an axis is a
`--sound` word without a line in this module, and a tag added to the dictionary is a
`--type` word without one either.
