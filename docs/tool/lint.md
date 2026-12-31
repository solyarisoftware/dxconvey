---
document_type: "proposal"
completeness: "partial"
completeness_scope: "Proposed findings, correction boundaries and command shape."
verification: "Design review only; there is no implemented lint command."
limitations: "Deferred beyond 0.1. Scope and safe correction policies still need decisions and tests."
---

# The linter: a proposal, not a command

> **Not available in 0.1.** The proposed `lint` command would list problems in a
> dump without changing it. The optional `fix` kind would write a separate copy.
> Neither is implemented. For the commands available now, see the [CLI reference](cli.md).

## 1. What a linter is for here

Today, start with `dxconvey show FILE` to identify a dump. Use `dxconvey show
sysex FILE` to locate messages and `dxconvey show all FILE` for the inventory
and checksum results. These reports do not certify every parameter or name byte.
The proposed question is: *what looks wrong in this file, and where?*

That is the whole job: **one answer that lists the findings of a dump, each with its
location and the evidence behind it**, and — as a second, optional step — a corrected
copy where a correction is a fact and not a guess.

Three things it is not:

* **not a validator of the SysEx format.**  The format is Yamaha's and the tool follows
  it; a linter must not invent its own stricter dialect.
* **not a repair tool.**  A parameter outside its range is a finding; the value it
  *should* have is unknown, and a tool that picks one writes a different sound.
* **not a gate on `show`.**  Reading a file and judging it are two answers, and a reader
  who wants only the first should not pay for the second.

## 2. Candidate findings and existing evidence

Reuse the parser and field definitions. A decoded value is evidence, not by
itself a reason to warn or to rewrite bytes.

| finding | what it reads, and the evidence the finding prints | fixable |
| --- | --- | --- |
| **checksum** | `sysex.checksum` against the byte the message carries: the offset of the message, the two values and the difference | candidate only: the sum can be recomputed, but the damaged byte is unknown |
| **range** | `dx7.RANGES` through `dx7.out_of_range`: the parameter, its value, the documented pair | no: the intended value is unknown |
| **unread bytes** | `sysex.Dump.junk` supplies junk intervals; `Bundle.unread_blocks` supplies names of recognised-unread blocks, not their offsets | no: trimming is a decision about the file |
| **name** | original name bytes, compared with a documented character/padding policy; `dx7._name` is only a display decoder | undecided: safe byte-level correction needs a documented policy |
| **duplicate** | the content hash of two slots of one bank: same name, different content (or the same content twice) | no |
| **supplement** | `Supplement.changed()` compares a present DX7II supplement with factory settings. Absence is not a default value. | no |
| **empty slot** | `Bundle.is_factory_slot()` checks the initialised voice and, if present, its supplement | no; off by default |

The last row is the one that decides the tone of the whole answer: an empty slot is not a
defect, it is an empty slot, and a linter that complained about every one would train a
reader to ignore it.  So the rule is listed and off by default, like a warning under
`--all` in `show`.

## 3. The shape, and why it is a kind and not a flag

A possible spelling would be `lint --fix`. That shape is rejected: **an
option that switches subject is a kind in disguise** — with the flag, every combination
becomes possible and the command must refuse half of them.  The same rule made
`show --counts` into `show counts` and `instrument --rates` into `instrument lfo rates`,
and the linter follows it:

| the command | the answer |
| --- | --- |
| `lint FILE` | the findings of one dump, one block each: the rule, the location, the evidence, the verdict |
| `lint fix FILE` | the same findings, then the path of the corrected copy and the register of what was changed and what was left alone |
| `-q` | one line per finding, for a script |
| `lint` with no file | exit 2, one sentence: the verb needs a dump (the same rule as `show`) |

What `fix` must never do, and the shape makes visible: **write in place**.  The corrected
copy is a new file beside the original (`NAME.fixed.syx`), the original is never touched,
and the answer names both. If the destination already exists, refuse to overwrite
it. A copy with a recalculated checksum is not proof of recovered sound data.

Proposed inspection exit codes: `0` no enabled rule found a problem, `1` findings,
`2` invalid command line. These are not current CLI guarantees.

## 4. What `fix` may correct, and why the list is short

A mismatch does not tell us whether the checksum or the payload is wrong.
Recomputing the checksum could make corrupted data appear valid. A proposed
correction must identify the exact message and preserve its payload, and the
report must distinguish recalculation from recovery.

Name repair remains a proposal: the display decoder substitutes dots for bytes
outside ASCII 32–126 and strips trailing spaces, but that does not
establish intended source bytes or a safe correction policy. Until that policy is decided,
name findings must not authorize rewriting bytes. Other findings are reported and left
alone:

* a parameter out of range is fixed by inventing a sound, and the tool does not invent;
* unread bytes are removed by deciding what the file is, and only its author can;
* a duplicate and a supplement that sets nothing are not damage, they are content.

The register of a `fix` therefore has three rows and not one: **corrected** (with the
byte and the old value), **left alone** (with the reason), and **not understood** (the
blocks the tool recognises and does not read, as `convert` already names them).

## 5. The order of the work, and the tests first

1. the **rules table** as data, one record per rule — the finding, the function that
   computes it, and whether a correction exists.  A rule is added by adding a record, and
   the sheet is generated from it, so the page cannot list a rule the code does not apply;
2. the **report**, on known-clean synthetic DX7 and DX7II fixtures: a linter that
   cannot say "nothing" first cannot be trusted to say "something";
3. a **corrupted copy made by a test**, one defect at a time, built with the helpers of
   `tests/test_cli_synthetic.py` and never by editing a sample — one finding per defect,
   at the right offset;
4. `fix`, initially limited to documented arithmetic corrections, with tests that the
   original file is untouched; name correction requires its own policy first;
5. the page of the verb, and the reference `docs/tool/cli.md` regenerated.

Measure findings per rule and false positives on documented clean fixtures. Keep
measurements of somebody's patch collection separate from general tool documentation.

## 6. Open questions, for the user and not for a session

* **Does a linter belong in a musician's tool?**  The first three verbs answer a
  musician's questions; this one answers a librarian's.  The argument for it: a dump that
  fails on an instrument *is* a musician's problem, and today the tool points at the
  symptom, never at the cause.
* **One dump at a time, or a folder?**  `show counts` is the one kind that takes a list,
  and a linter over the collection is close to what `tools/` measures today.  The
  proposal is one dump; a `lint counts`-like kind would be a second decision.
* **Which corrections are safe?** Define when checksum recalculation is allowed
  and whether any name-byte change is justified. The design reserves `lint` and
  `lint fix`; agreeing on those names does not enable either command.
