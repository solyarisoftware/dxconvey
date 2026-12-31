---
document_type: "design"
completeness: "substantial"
completeness_scope: "Version metadata, publication state and command-line compatibility promises."
verification: "Local package metadata, about output and version-policy regression tests."
limitations: "Release metadata changes require approval; an unpublished version is not a release."
---

# The version, and what it promises

Run `dxconvey --version` to identify the build. Run `dxconvey about` to check
its date and release status. Two builds can show the same working number during
release preparation, so the number alone does not tell you whether the software
has been released.

The first public release is planned as **0.1.0**, referred to as **0.1** in announcements.
A target date is not a release date: the current tree remains unreleased until
publication is explicitly approved. A published 0.x can still
change its command-line contract: publication and a 1.x stability promise are different
facts. The first publication does **not** automatically make the version 1.0.0.

## 1. One number, in one place

| where | what it holds |
| --- | --- |
| `dxconvey/__init__.py` | `__version__`, `__date__` and the explicit publication flag `__released__`: the authoritative metadata; the unpublished working tree keeps the flag false |
| `pyproject.toml` | `dynamic = ["version"]` and `version = { attr = "dxconvey.__version__" }`: the build reads the package and writes the same number in the wheel |
| `dxconvey --version` | one line, `dxconvey <number>`, for a script |
| `dxconvey about` | `version` and `date` as the first two rows of the page, with the promise the number carries |

Two literals were two numbers that could disagree, and nothing on the screen would say
which one is the tool: `tests/test_about.py::test_the_version_lives_in_one_place`
refuses a second one.  The wheel a user installs inherits the number from the package,
so `pip show dxconvey`, `--version` and `about` answer the same thing by construction.

### The date, in the same module

`__date__` sits beside `__version__` because the two are **one fact in two halves**,
and it is written there for the same reason: a date in a second file is a date that
ages alone.  What the date means depends on the state of the number, and the page says
both things in two adjacent rows:

| while the version is | the `date` row is |
| --- | --- |
| any number, unpublished | the day this number was written — the day of the tree, not a release that has not happened |
| any published version, including `0.x.y` | the date of the release that number names |

So the pair moves **together**: the change that earns a new number writes the new day
in the same edit, and the `state` row of `about` says which of the two readings holds.
The date is checked as a fact, not as a shape alone:
`tests/test_about.py::test_the_date_sits_beside_the_version_and_is_a_day` wants the ISO
form, a day that exists and a day that has come — a typed 2027 is the error nobody
would notice until it had aged wrong.

`--version` keeps printing the number alone.  A script that wants to know *when* reads
`dxconvey -q about` and takes the second row.

## 2. The three numbers

`MAJOR.MINOR.PATCH`, with the meaning semantic versioning gives them, and the reading
this tool gives of *breaking*:

| number | moves when | examples from the register |
| --- | --- | --- |
| `PATCH` | an answer is **wrong** or unreadable and is corrected; no word of the contract changes | a release printed in the wrong unit, a name truncated one character too early |
| `MINOR` | something is **added** — a verb, a kind, an option, a document — or an answer is reshaped (a column, a heading, a sentence rewritten) | a new search command; regrouped help headings |
| `MAJOR` | a **script breaks**: an option is withdrawn, a kind is renamed, an exit code changes meaning, the columns of a `-q` row move | a removed option or renamed subject |

On a 0.x line the contract may still change; such changes must be documented before
publication, not disguised as a compatibility promise. `1.0.0` is the later stability
milestone, not a synonym for the first public version. The `about` state combines the
explicit `__released__` flag with the compatibility promise derived from the number:
a published 0.x says released while still warning that its command line may change.

## 3. What the contract is

The CLI contract distinguishes script-facing behaviour from presentation.
When automating a workflow, use the documented command and its exit status
rather than matching a sentence or relying on [column widths](alignment.md).
The following boundaries guide version changes; 0.x remains subject to change.

**inside the contract**

- the **verbs**, the **kinds** and the **options**, by name — `show counts` is not
  going to be called `show tally`;
- the **exit codes**: `0` done, `1` the file was read and the answer is *none* or its
  content is malformed, `2` the command line is wrong;
- the **rows of `-q`**: the documented units and field order for each command.
  For example, `-q convert` lists written paths, whereas `-q show voice` lists
  voices. Paths and voice names can contain spaces; these are not CSV records;
- **`--version`**: one line, `dxconvey <number>`;
- the three **generated documents** — `docs/tool/cli.md`,
  `docs/instrument/dx7-algorithms.md`, `docs/instrument/microtuning.md` — because each
  one is what its command prints (`docs check` is the measure).

**outside the contract**

- the prose of a sheet: the wording of a sentence, the order of two paragraphs, the
  legend at the bottom of a figure;
- the drawing of a figure — a curve may be redrawn at another resolution without changing script-facing data;
- a table's exact column widths.

Reshaping an answer is therefore `MINOR` and not `MAJOR`: the reader of `-q` keeps
their rows, the reader of the prose re-reads a page.

## 4. Who moves the number, and when

The number moves in the change that earns it, not in a release commit written later: a
change that adds a verb bumps `MINOR` and records the old and new numbers.  A `PATCH` for a fix is the
common case and the cheapest.  `__date__` moves in that same edit — a number without
its day is a number whose reader cannot tell a bug report of last year from one of
last week.

The current exception to that increment policy is first-release preparation:
0.1.0 is retained rather than incrementing an unpublished
working number for every preparation edit. Its exact release metadata is set only in the
explicitly approved release change: number, release date and `__released__ = True`.
Neither a major number nor a README refresh constitutes publication, and this preparation
does not authorise writing the public clone or changing the live site. The later 1.0.0
milestone requires its own stability decision.

## 5. Where the number goes, and where it does not

The version appears in `--version`, `about`, the wheel and the release record.
Publishing it on a project page or website requires separate approval.

It does **not** go:

- **inside an answer of `show` or `convert`**.  Rule 8 asks of every line whether it is
  true of *this* file: the version of the tool is true of no dump, and a report that
  names its author's release is a report that ages on the reader's disk;
- **inside `docs/tool/cli.md`**, the generated reference.  The document is what the
  parser prints: a number written in it would make `docs check` fail on every bump for a
  change of file and not of content, and the reference would have to be regenerated to
  say something the parser does not say;
- **in the README of an exported package**, for now: version credit in generated
  package reports is a deferred enhancement, not part of the current export contract.

The **licence** is stated in the distribution's `LICENSE` file rather than inferred
from the `about` page.

## 6. How it is verified

| what | who measures it |
| --- | --- |
| the number is written once, and the build reads it | `tests/test_about.py::test_the_version_lives_in_one_place` |
| the number is `MAJOR.MINOR.PATCH` | `tests/test_about.py::test_the_version_is_a_semantic_version` |
| the date stands beside the number, is a day, and is not in the future | `tests/test_about.py::test_the_date_sits_beside_the_version_and_is_a_day` |
| `--version` is one line and nothing else | `tests/test_about.py::test_the_flag_prints_the_number_alone` |
| the page prints the number, its compatibility promise and publication status independently | `tests/test_about.py::test_the_page_prints_one_row_per_fact`, `::test_the_page_says_which_promise_the_number_carries`, `::test_publication_status_is_independent_of_the_version_number` |
| a page inside the report's width, with no figure alphabet | `tests/test_about.py::test_the_page_is_inside_the_report_and_has_no_braille` |
| the document and the tool cannot disagree about which commands exist | `tests/test_cli.py::test_the_cli_document_is_generated_from_the_parser`, `dxconvey docs check` |
