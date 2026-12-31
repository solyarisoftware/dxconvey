"""The shipped package: one folder per instrument, plain text reports, no markup.

```
DX7/        the converted banks, and beside each the report of its 32 voices
DX7II/      the source All-Data dump, and the report of what it holds
README.txt  the only prose: what it is, how to load it, what it claims
LICENSE.txt the licence of the patches, copied verbatim from beside the dump, or
            nothing if the author wrote none
```

Every file is plain **text**, so it reads the same in Notepad as in a terminal:
no Markdown, no tables, headings underlined, figures as indented blocks.  The
reports are the ones the command line already draws — the sheet of a voice with
its algorithm diagram, the sheet of a performance with the two voices, the block
map of the dump — written to a file instead of to a terminal.  The DX7 report
adds, under each voice, what the conversion did to it: the two rules that rewrite
bytes, and what a DX7 has no place for.
"""

from __future__ import annotations

import datetime
from pathlib import Path

from . import report
from .bundle import Bundle
from .output import write_complete_file
from .convert import (
    DEFAULT_FUNCTION_PARAMS,
    DEFAULT_PEG_FACTORS,
    bank_artifacts,
    bank_stem,
    is_dx7ii_source,
    peg_table,
    preflight_output,
)

DX7 = "DX7"
DX7II = "DX7II"
README = "README.txt"


def _section(title: str) -> list[str]:
    """A plain text heading: the title, underlined with dashes."""
    return [title, "-" * len(title), ""]

#: The four ranges a pitch EG is programmed with, in the order a table multiplies
#: them: the label belongs to the range, and the factor to the table in use.
PEG_RANGES = ("8 octaves", "4 octaves", "1 octave", "1/2 octave")

#: Where the credits of the *patches* are read from, beside the source dump.  The
#: tool never assumes who programmed the voices: a file that is not there means the
#: package does not know, and it says nothing rather than naming the wrong person.
CREDITS_FILE = "CREDITS.txt"

#: Where the *licence* of the patches is read from: beside the source dump, and by the
#: same rule as the credits.  The terms are the author's, they cover the data and not the
#: tool, and a file that is not there means the package carries no `LICENSE.txt` and its
#: README no licence section.  The tool writes no terms of its own: a package made from
#: somebody else's bank must not inherit the licence of these patches.
LICENSE_FILE = "LICENSE.txt"

#: The credits of the *tool*.  These do not change with the patches, and they are
#: what a package carries whatever collection it was made from.
TOOL_NAME = "dxconvey"
TOOL_URL = ""  # the public repository, once it exists


def patches_credits(bundle: Bundle) -> list[str]:
    """The credit lines declared beside the source dump, or nothing.

    The file sits next to the data it describes, so it travels with it: another
    collection ships its own, and the tool needs no default and no flag.
    """
    path = bundle.path.parent / CREDITS_FILE
    if not path.is_file():
        return []
    lines = [line.rstrip() for line in path.read_text(encoding="utf-8").splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def patches_licence(bundle: Bundle) -> bytes | None:
    """The licence declared beside the source dump, **verbatim**, or nothing.

    Bytes and not lines: what a package carries is the file its author wrote, so a
    reader can check the two with `cmp` and no re-wrapping stands between them.
    """
    path = bundle.path.parent / LICENSE_FILE
    return path.read_bytes() if path.is_file() else None


def _licence_title(blob: bytes) -> str:
    """The first non-empty line of the licence: its name, in its author's words.

    Read from the file and not from a constant, because the name of a licence is part
    of the licence: the tool prints what the file says and knows nothing more.
    """
    for line in blob.decode("utf-8", "replace").splitlines():
        if line.strip():
            return line.strip()
    return ""


def source_report(bundle: Bundle) -> list[str]:
    """The DX7II dump: the map of its blocks, then the sheet of each performance."""
    lines = [report.render_diagram(bundle), ""]
    for performance in bundle.performances:
        lines.append(report.render_performance(bundle, performance))
        lines.append("")
    return lines


def _bank_list(bundle: Bundle, bank_id: int | None = None) -> list[str]:
    """One numbered line per bank file, in the order they are loaded.

    The name comes from `convert.bank_stem`, the same function that names the files:
    with `--bank-id` the number is part of the name, and a list built here with the
    stem alone would point at files the package does not hold.
    """
    dx7ii = is_dx7ii_source(bundle)
    return [
        (
            f"    {index}. {DX7}/{bank_stem(bundle, bank, bank_id)}.syx — the voices the "
            f"DX7II dump keeps in slots {bank.slot_range()}"
            if dx7ii
            else f"    {index}. {DX7}/{bank_stem(bundle, bank, bank_id)}.syx — positions "
            f"{bank.slot_range()} of the bank"
        )
        for index, bank in enumerate(bundle.voice_banks, start=1)
    ]


def _peg_used(factors: tuple[float, ...]) -> list[str]:
    """The sentence that names the table this package was made with.

    It is built from the factors of the run and not from a constant: the paragraph
    printed the four factors of `proportional` whatever the run used and substituted
    only the *name*, so a package made with `--peg-factors halving` said in one
    paragraph that its factors were the table called halving, that halving was not
    used, and that halving was the default — of which one was true.
    """
    name = peg_table(factors)
    if name == "custom":
        return [
            "These four factors are the ones the command line gave, through",
            "`--peg-factors`: the tool ships two tables by name, and this is neither.",
        ]
    return [f"These factors are the table called {name}, and this package uses it."]


def _how_a_conversion_works(
    factors, steps: str, function_params: str, stem: str, stats
) -> list[str]:
    """The two rewrites, the two tables, and what the move cost — a DX7II source."""
    return [
        "A DX7II voice contains a whole DX7 voice, unchanged, with a second block of",
        "parameters beside it. The DX7 part is copied byte for byte; only two things",
        "are rewritten, because a DX7 would read them with another meaning.",
        "",
        "R1 — amplitude modulation sensitivity. The DX7II sets it for each operator.",
        "Where the two sources disagree the DX7II value wins, and anything above 3",
        "becomes 3, because a DX7 has four steps and no more.",
        "",
        "R2 — the four pitch EG levels. A DX7II voice chooses how far its pitch",
        "envelope travels, while a DX7 has a single fixed range. The four levels are",
        "rescaled around the centre 50 by a factor that depends on the range the voice",
        "was programmed with:",
        "",
        steps,
        "",
        *_peg_used(factors),
        "",
        "Both named tables are choices, not measurements. Proportional (50, 25, 6.25, 3.125)",
        "follows the nominal width of the range — a voice programmed for a quarter of",
        "the travel is scaled by a quarter — and it is the default. Halving (50, 32,",
        "16, 8) does not follow the range, and its first step (50 -> 32) is not a",
        "halving at all; it keeps more of the original movement, which is a legitimate",
        "choice but a different one.",
        "",
        "The conversion is experimental in that sense: the bytes are exact and were",
        "verified one by one, the sound is not. Nobody has put either result side by",
        "side with a DX7II, and docs/tool/peg-tables.md documents both tables.",
        "",
        "Everything else a DX7II voice holds and a DX7 has no place for is listed in",
        "the report beside each bank, voice by voice: aftertouch, mod wheel and foot",
        "controller assignments, portamento, unison, the LFO trigger mode, fractional",
        "scaling. The performance layer — dual and split, detune, micro tuning, panning",
        "— is not converted at all.",
        *_function_paragraph(function_params, stem),
        "",
        *(
            [
                f"The {stats['performance_slots']} performances of the dump are not "
                "converted either:",
                f"{DX7II}/{stem}.txt draws them, names the voice slots they use, and "
                "shows the",
                "two algorithms side by side, so one can still be rebuilt by hand in Dexed.",
            ]
            if stats["performance_slots"]
            # a dump of voices only: the layer is not converted, and there is none
            # of it here, which is another sentence than "the 0 performances"
            else [
                "This dump carries no performance, so there is no performance layer",
                "to leave behind: the voices are all it holds.",
            ]
        ),
        "",
        *_section("What this conversion does not claim"),
        "This is a nominal mapping, not a verified acoustic match. The voices play, and",
        "they carry the FM data they were programmed with, but nobody has put them side",
        "by side with a DX7II. Two differences are there by construction: the pitch EG",
        "rescaling is a choice, and every parameter listed as lost is gone.",
        "",
    ]


def _what_the_files_are(function_params: str, stem: str, stats) -> list[str]:
    """Nothing is converted: the source is already a DX7 — or says nothing about it."""
    return [
        "Nothing is rewritten. The bank goes out as it came, split into files of 32",
        "voices so that a librarian can load them one at a time, and the report beside",
        "each file is the sheet of the voices it holds — algorithm, operators, envelopes",
        "and levels as the bank has them.",
        "",
        "This source carries no DX7II supplement, so this package says nothing about",
        "DX7II slots or losses: if the file was a DX7II bank whose supplement is not in",
        "it, that cannot be known from here.",
        "",
        "Each voice's sound type and behaviour in the report are measured from the bytes",
        "themselves, so they describe what the file plays and not what someone called",
        "it.",
        "",
    ]


def _function_paragraph(mode: str, stem: str) -> list[str]:
    """The instrument-wide settings, in the words of the mode this package was built in.

    The README is the document the recipient reads, so it names a file only when
    the file is in the package: with `register` the settings are recorded and not
    sent, with `sysex` the block of messages is beside the banks, and with `off`
    the optional settings section is omitted but essential controller evidence remains.
    """
    head = [
        "",
        "The fourteen DX7 function parameters do not live in the voice data either:",
    ]
    if mode == "off":
        return head + [
            "this package omits the optional settings table and parameter change file.",
            "The reports still explain controller ranges, adaptations and unknowns per",
            "voice. A DX7 holds one set for the whole instrument; emulator settings need",
            "target-specific configuration, not just a voice file.",
        ]
    body = head + [
        "they are shared by the whole instrument, while a DX7II keeps them per voice,",
        "so the report names them voice by voice (mono/poly, the pitch bend range and",
        "step, portamento, and the range and assignment of the four controllers,",
        "recomposed from the DX7II's per-destination ranges).",
    ]
    if mode == "sysex":
        return body + [
            "",
            f"The folder {DX7}/{stem}--function-params/ holds the values to send to",
            "the DX7, one parameter change file per setting. The report beside each",
            "bank names the file of each voice. Send only the file of the voice about",
            "to be played: a DX7 holds one set at a time.",
        ]
    return body + [
        "",
        "They are recorded, not sent: no parameter change file is in this package, so a",
        "setting that matters is dialled in on the DX7 by hand.",
    ]


def package_readme(
    bundle: Bundle,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
    today: str | None = None,
    function_params: str = DEFAULT_FUNCTION_PARAMS,
    bank_id: int | None = None,
) -> list[str]:
    """The package's one prose document, in plain text: no markup at all.

    English, because it travels with the banks.  Every other file of the package
    is a plain text report; this one is no different, so it opens in Notepad as
    it was written.  Headings are underlined, figures are indented blocks.
    """
    today = today or datetime.date.today().isoformat()
    stem = bundle.path.stem
    stats = bundle.stats()
    banks = len(bundle.voice_banks)
    licence = patches_licence(bundle)
    steps = "\n".join(
        f"    {label:<12}-> {value:g}" for label, value in zip(PEG_RANGES, factors)
    )
    title = (
        f"{stem} — DX7II patch bank, converted for the DX7"
        if is_dx7ii_source(bundle)
        else f"{stem} — DX7 voice bank, split so a librarian can load it"
    )
    lines = [
        title,
        "=" * len(title),
        "",
        *(
            [
                f"The {stats['voice_slots']} voices of {bundle.path.name}, a Yamaha DX7II "
                "All-Data dump,",
                "converted to the DX7 format so that Dexed and a real DX7 can load them.",
            ]
            if is_dx7ii_source(bundle)
            else [
                f"The {stats['voice_slots']} voices of {bundle.path.name}, a DX7 voice bank,",
                "already in the format Dexed and a real DX7 load: these files are that",
                "bank, split so that a librarian can show the voices one by one.",
            ]
        ),
        "",
        *_section("What is in here"),
        "    DX7/          the DX7 banks, and beside each the report of its 32 voices",
        "    DX7II/        the original dump, as it is, and the report of what it holds",
        *(
            ["    LICENSE.txt   the licence of the patches, in full"]
            if licence
            else []
        ),
        "",
        *_section("Loading a bank in Dexed"),
        "Load a bank as a cartridge: the menu entry \"Import original DX sysex...\",",
        "by dragging the file onto the window, or through the cartridge browser.",
        "Dexed holds one 32-voice cartridge at a time, so",
        f"{'the two banks are loaded one after the other' if banks > 1 else 'the bank is loaded on its own'}:",
        "",
        *_bank_list(bundle, bank_id),
        "",
        *(
            [
                "Inside a loaded bank the voices are numbered 1 to 32: that is the",
                "position inside the file, and it is what Dexed, a real DX7 and any",
                "librarian show. The number in parentheses in the report beside the bank",
                "— 29 (DX7II 61) — is the slot that voice had in the original dump",
                *(
                    [f"— which is what the performance sheets in {DX7II}/{stem}.txt refer to."]
                    if stats["performance_slots"]
                    # a dump of voices only has no sheet to send the reader to
                    else ["— nothing in this package refers to it: no performance is here."]
                ),
            ]
            if is_dx7ii_source(bundle)
            else [
                "Inside a loaded bank the voices are numbered 1 to 32: that is the",
                "position inside the file, and it is what Dexed, a real DX7 and any",
                "librarian show. The report beside the bank is the sheet of its voices:",
                "algorithm, operators, envelopes and the levels as the bank holds them.",
            ]
        ),
        "",
        *_section("How the conversion works" if is_dx7ii_source(bundle) else "What is in the files"),
        *(
            _how_a_conversion_works(factors, steps, function_params, stem, stats)
            if is_dx7ii_source(bundle)
            else _what_the_files_are(function_params, stem, stats)
        ),
        *(
            [
                *_section("License"),
                f"    {_licence_title(licence)}",
                "",
                f"The terms in full are in {LICENSE_FILE}, in this folder. Whether this",
                "package may be passed on to somebody else is what that file answers.",
                "",
            ]
            if licence
            else []
        ),
        *_section("Credits"),
        *([f"    {line}".rstrip() for line in patches_credits(bundle)] + [""]
          if patches_credits(bundle) else []),
        f"    Converted with {TOOL_NAME}",
        *([f"    {TOOL_URL}"] if TOOL_URL else []),
        f"    Converted {today}",
    ]
    return lines


def package_contents(
    bundle: Bundle,
    factors: tuple[float, ...],
    function_params: str = DEFAULT_FUNCTION_PARAMS,
    bank_id: int | None = None,
) -> list[tuple[Path, bytes]]:
    """Every file of the package as ``(relative path, bytes)``, without writing.

    The bank files and their reports are the ones :func:`convert.bank_artifacts`
    builds for the flat path: the package puts the same documents below ``DX7/``
    and adds what only it has — the source dump, the report of the dump, the way
    in.  The refusals (malformed source, no bank, more than two, unpaired
    supplements) live there too, so both destinations refuse for the same reasons.
    """
    contents = [
        (Path(DX7) / name, content)
        for name, content in bank_artifacts(bundle, factors, function_params, bank_id)
    ]
    contents.append((Path(DX7II) / bundle.path.name, bundle.blob))
    contents.append((
        Path(DX7II) / f"{bundle.path.stem}.txt",
        ("\n".join(source_report(bundle)) + "\n").encode("utf-8"),
    ))
    licence = patches_licence(bundle)
    if licence is not None:
        contents.append((Path(LICENSE_FILE), licence))
    contents.append((
        Path(README),
        (
            "\n".join(
                package_readme(
                    bundle, factors, function_params=function_params, bank_id=bank_id
                )
            ) + "\n"
        ).encode("utf-8"),
    ))
    return contents


def convert_package(
    bundle: Bundle,
    out: Path,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
    function_params: str = DEFAULT_FUNCTION_PARAMS,
    bank_id: int | None = None,
) -> list[Path]:
    """Write the package below ``out``, in a folder named after the source dump.

    ``out`` is the folder that *contains* the package, not the package itself: the
    name is inherited from the dump, so it is typed once, where it is already
    implied, and the package of another bank cannot land on top of this one.
    Publishes complete files without overwrite; earlier files may remain on failure.
    """
    if out.exists() and not out.is_dir():
        # Python's own `[Errno 20] Not a directory` names the errno; this names the
        # mistake and the option that made it
        raise ValueError(f"-o names a file, not a directory: {out}")
    # Python 3.14 treats '..syx' and '...syx' as suffixless. Reject names
    # that would select the current or parent directory on earlier runtimes too.
    stem = bundle.path.stem
    if stem in (".", "..") or bundle.path.name.rpartition(".")[0] in (".", ".."):
        raise ValueError(f"invalid package folder {stem!r}: rename the source file")
    root = out / stem
    # Preflight the whole set before any write, as `convert banks` does.
    artifacts = [
        (root / relative, content)
        for relative, content in package_contents(bundle, factors, function_params, bank_id)
    ]
    preflight_output(out, artifacts)
    for path, content in artifacts:
        write_complete_file(path, content)
    return [path for path, _ in artifacts]
