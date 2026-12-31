"""Command line interface: ``dxconvey show FILE.syx``

The commands fall into six groups, and the group is what the answer is about.
``show`` reads a dump: with no kind it is the *inventory* of everything the file
holds, with a kind it draws the *sheets* of that kind of entity. ``instrument``
describes the machine itself, whatever one owns — ``memory``, ``algorithm``,
``tuning``, ``envelope``, ``scaling`` and ``lfo`` are its kinds, and none of them
needs a dump. ``convert`` is the only command that writes output files, and the
fourth group is the reference: ``help`` prints the command pages and ``docs`` the
generated documents.

Most analyses take one ``.syx`` dump; one-dump commands accept a directory only
when it contains exactly one dump.  ``instrument algorithm --in`` and
``instrument tuning --in`` can read multiple dumps, and the generated documents
(`docs algorithms`, `docs tuning`, `docs cli`) can count source directories.
They need no dump.  ``convert`` is the only command that writes output files.
"""

from __future__ import annotations

import argparse
import copy
import functools
import math
import os
import re
import sys
import textwrap
from dataclasses import replace
from pathlib import Path

from . import (
    __version__,
    about as about_module,
    algorithms,
    memory as memory_module,
    dx7,
    envelope,
    lfo,
    intonation,
    microtuning,
    scaling,
    sounds,
)
from .bundle import Bundle, load
from .figures import glyphs
from .text import REPORT_WIDTH, plural
from .convert import (
    DEFAULT_FUNCTION_PARAMS,
    DEFAULT_PEG_FACTORS,
    FUNCTION_PARAM_MODES,
    OutputConflictError,
    SourceError,
    InvalidVoiceData,
    SupplementWithoutVoice,
    UnmatchedSupplements,
    VoiceDumpWithoutBank,
    convert_banks,
    convert_performances,
    convert_voices,
    parse_peg_factors,
    peg_table,
    performance_selection,
    voice_selection,
    validate_bank_id,
)
from .package import convert_package
from .portability import render_voice_portability
from . import report
from .report import (
    algorithm_usage,
    convert_report,
    has_records,
    sysex_rows,
    render_algorithms,
    render_brief,
    render_counts,
    render_sysex,
    render_performance,
    render_performance_full,
    render_records,
    render_text,
    render_voice,
)
from .publication import strip_private
from . import taxonomy
from . import search as search_module
from . import recipe as recipe_module
from .taxonomy import describe_performance, describe_voice


#: The root of the checkout this package lives in: the generated documents, the
#: reference dumps and `docs check` are found there, whatever directory the command
#: is run from.  A relative path would make the answer depend on where the reader
#: stands: from another directory the same command would print a document without
#: the counts.
_ROOT = Path(__file__).resolve().parent.parent

#: an optional one-line file at the root of the checkout that names, relative to it,
#: the directory of dumps the generated reference documents count when ``--in`` is
#: not given.  A checkout without it generates the documents without counts.
_REFERENCE_DUMPS_FILE = "reference-dumps.txt"

#: The kinds of record ``show`` knows, in the order the help lists them, and the
#: line that says what each one is.  ``all`` is the inventory and the default.
_KIND_HELP = {
    "summary": "the numbers: what the file is, what it holds and what it lacks",
    "all": "the complete inventory: performances, voices, instrument data and SysEx messages",
    "voice": "the voice data this dump holds, with any DX7II supplement",
    "portability": "what a DX7 voice file keeps, changes or cannot carry from each voice",
    "performance": "the performances this dump holds: which voice plays which keys",
    "sysex": "the SysEx messages of one dump: one row per message, with its offset and its size",
    "counts": "the count of one list of dumps: how much a set of banks holds",
    "micro-tuning": "the micro tuning records (MCT)",
    "key-scaling": "the fractional key scaling records (FKS)",
    "system": "the system set-up (SYS)",
    "other": "any other universal dump, recognised by its LM identifier",
}

_ONE_FILE = "one .syx file"

#: The kinds of `instrument`, in the order the help lists them, and the line that
#: says what each one is.  They are the machine's parts, not a dump's.
_INSTRUMENT_KIND_HELP = {
    "memory": "what a voice, a performance and a file are made of",
    "algorithm": "the reference sheet of the 32 DX7 algorithms",
    "tuning": "the thirteen intonations a performance can select",
    "envelope": "one DX7 envelope in seconds, from its four rates and four levels",
    "scaling": "the keyboard level scaling of one operator",
    "lfo": "the low frequency oscillator: six waveforms, a speed, a delay",
    "description": "how a voice is described, in words: the tag, the behaviour, the confidence",
    "behaviour": "the fourteen axes of behaviour, and the rule behind every word",
    "sound-type": "how the tag is decided: the cells, the neighbourhood, the name",
}

#: the options of the inventory that take a value: the scan for the kind has to
#: step over them, or the value would look like the kind
_SHOW_VALUE_OPTIONS: tuple[str, ...] = ()

#: said once, in the two commands that draw a sheet
_SHEET_NOTE = (
    "A sheet says what a reader has to know before believing it: what a DX7 would "
    "do with the voice, and what nothing in the file says."
)

#: Shared by the optional voice-list column and the dedicated assessment.
_PORTABILITY_NOTE = (
    "\n\nThe portability verdict describes data transfer. "
    "`exact`: structural transfer without adaptation or omission under the "
    "declared mapping rules, not acoustic equivalence. `close`: "
    "everything arrives, but on coarser values (the amplitude modulation "
    "sensitivity collapses, the pitch EG levels are rescaled), so nothing is lost "
    "and the values move. `lossy`: a setting such as a controller range or "
    "unison cannot be stored in a DX7 voice. A `?` means the file carries "
    "supplements but not for that voice, "
    "so the file cannot say."
)


#: How a figure is drawn, said once: the same sentence was written into three
#: declarations of `--glyphs`, and a legend copied by hand is a legend that drifts.
_GLYPHS_HELP = (
    "how the figure is drawn: braille (2 × 4 dots per cell, the default), block "
    "(a half block per cell) or dot (three thin marks per cell) — the last two are "
    "for a font without Braille, and dot is the finer of them"
)

#: What the dump of an operator is for, said once: two sentences had grown.
_SEED_HELP = (
    "the dump (.syx file) to read an operator from: the arithmetic of those bytes "
    "in seconds and decibels, with controls for an individual operator's model "
    "beyond the stored timings in `show voice --sheet`"
)
_SEED_SCALING = "the dump (.syx file) to read an operator from"


#: Which machine an `instrument` answer is about: the tag is the
#: code's verdict and it opens every sheet, because an answer about the machine that
#: does not say which machine is a defect.  The intonations are the only kind that is
#: `[DX7II only]`; everything else holds on both, the voice data being shared.
_MACHINE_TAG = {"tuning presets": dx7.DX7II_ONLY}


def _machine(args: argparse.Namespace, kind: str) -> None:
    """The first line of an `instrument` answer: the family, and the machine.

    `-q` keeps its contract — one row per item — and prints no legend: it is the
    outermost depth, so the line that says *which machine* is part of the sheet and
    not of the row.
    """
    if not getattr(args, "quiet", False):
        print(f"{dx7.FAMILY} · {_MACHINE_TAG.get(kind, dx7.BOTH)}")


def _voice_selector(
    parser: argparse.ArgumentParser,
    *,
    source: bool = True,
    named: bool = True,
    operator: bool = True,
    required_slot: bool = False,
    seed: str = _SEED_HELP,
) -> None:
    """The options that say *which* voice and operator to read, declared once.

    `--in`, `--name`, `--slot` and `--op` were written out by copy in `envelope`,
    `scaling`, `lfo voice` and `tuning voice`, with three wordings (*"with --in"*
    present or not) and two shapes of the same refusal.  Declared here, they cannot
    drift, and the four verbs answer about a voice in the same words.
    """
    if source:
        parser.add_argument(
            "--in", dest="source", action="append", metavar="PATH", help=seed
        )
    # the words of a selector that has no `--in` do not promise one: `lfo voice`
    # names its dump in the positional
    suffix = " (with --in)" if source else ""
    choice = parser.add_mutually_exclusive_group()
    if named:
        choice.add_argument(
            "--name",
            default=None,
            metavar="TEXT",
            help=f"the voice whose name contains TEXT{suffix}",
        )
    choice.add_argument(
        "--slot",
        type=int,
        default=None,
        metavar="N",
        required=required_slot,
        help=f"the voice N as the DX7II displays it, 1-64{suffix}",
    )
    if operator:
        parser.add_argument(
            "--op",
            type=int,
            default=None,
            metavar="N",
            help=f"the operator 1-6{suffix}",
        )


def _figure_options(
    parser: argparse.ArgumentParser,
    *,
    plot: str,
    axis: tuple[str, ...] | None = None,
    width: str = "width in characters (default 80)",
    height: str = "height in rows (default 16)",
    window: bool = False,
    table: str = "the figure only",
) -> None:
    """The options of a figure: one implementation, three geometries.

    Every kind that draws declared `--plot`, `--width`, `--height`, `--glyphs` and
    `--no-table` for itself — the same sentences three times, with three sets of
    defaults.  The geometry is a real difference (an envelope is taller than the
    LFO's grid), so it is a parameter; the wording is not, so it is written once.
    """
    parser.add_argument("--plot", action="store_true", help=plot)
    if axis is not None:
        parser.add_argument(
            "--axis",
            choices=axis,
            default=None,
            help="vertical axis: "
            + (
                "dB below the maximum (default), level 0-99 or linear amplitude"
                if "amplitude" in axis
                else "dB (default) or level steps"
            ),
        )
    if window:
        parser.add_argument(
            "--cycles",
            type=float,
            default=None,
            metavar="N",
            help="with --plot: how many cycles of the LFO the figure holds (default 2)",
        )
        parser.add_argument(
            "--seconds",
            type=float,
            default=None,
            metavar="SECONDS",
            help="with --plot: the window in seconds instead of cycles",
        )
    parser.add_argument(
        "--width", type=int, default=None, metavar="CELLS", help=width
    )
    parser.add_argument(
        "--height", type=int, default=None, metavar="ROWS", help=height
    )
    parser.add_argument(
        "--glyphs",
        choices=tuple(glyphs.GLYPHS),
        default="braille",
        metavar="MODE",
        help=_GLYPHS_HELP,
    )
    parser.add_argument(
        "--no-table",
        action="store_true",
        help="with --plot: the figure only" if window else table,
    )


def _family(sub: argparse._SubParsersAction, title: str) -> None:
    """A bare title line in the subcommand help, to separate the groups.

    ``argparse`` has no subcommand groups — two calls to ``add_subparsers`` would
    not even parse, because the first action rejects a command it does not know —
    so the title goes into the list of pseudo actions the help formatter walks.
    ``test_the_help_separates_the_groups`` draws ``--help`` and fails if a future
    Python stops printing it.
    """
    sub._choices_actions.append(sub._ChoicesPseudoAction(title, (), ""))


def _numbers(specs: list[str], default: list[int], label: str) -> list[int]:
    """``5``, ``5,7`` or nothing (the default): the numbers a command was given.

    Only the numbers are read here; whether the instrument has them is the
    business of the command, which reports it the way it reports every mistake.
    A token that is not a number is a ``ValueError``, like every other wrong
    value: the command prints it and exits 2, it does not raise out of ``main``.
    """
    numbers: list[int] = []
    for spec in specs:
        for chunk in spec.replace(" ", "").split(","):
            if not chunk:
                continue
            try:
                numbers.append(int(chunk))
            except ValueError:
                shown = _diagnostic_token(chunk, "  ")
                raise ValueError(f"not a number for {label}: {shown}") from None
    return sorted(set(numbers)) or default


def _algorithm_numbers(specs: list[str]) -> list[int]:
    """The algorithms asked for: numbers, a comma separated list, or all 32."""
    return _numbers(specs, [alg.number for alg in algorithms.ALGORITHMS], "algorithm")


def _one(path: str) -> Bundle | None:
    """The single dump named on the command line, or ``None`` with the reason on stderr."""
    if not Path(path).exists():
        _refuse(f"no such file or directory: {path}")
        return None
    bundles = load([path])
    if not bundles:
        _refuse(f"no .syx files found in {path}")
        return None
    if len(bundles) > 1:
        _refuse(f"{path} holds {len(bundles)} dumps and one is expected: "
            "choose one .syx file")
        return None
    return bundles[0]


def _dumps(paths: list[str]) -> list[Bundle] | None:
    """The dumps named on the command line, or ``None`` with the reason on stderr."""
    missing = [p for p in paths if not Path(p).exists()]
    if missing:
        for path in missing:
            _refuse(f"no such file or directory: {path}")
        return None
    bundles = load(paths)
    if not bundles:
        # the sentence names where it looked: a directory or a file, both are paths
        where = ", ".join(paths)
        _refuse(f"no .syx files found in {where}")
        return None
    return bundles


def _one_dump(paths: list[str]) -> Bundle | None:
    """``--in``: the one dump a reference sheet answers about."""
    bundles = _dumps(paths)
    if bundles is None:
        return None
    if len(bundles) > 1:
        _refuse(f"--in takes one dump, not {len(bundles)}: the sheet says "
            "what one file does with it")
        return None
    return bundles[0]


def reference_dumps() -> list[Bundle]:
    """The dumps the checkout names in ``reference-dumps.txt``, or none."""
    named = _ROOT / _REFERENCE_DUMPS_FILE
    if not named.is_file():
        return []
    name = named.read_text(encoding="utf-8").strip()
    directory = _ROOT / name
    return load([directory]) if name and directory.is_dir() else []


def _dumps_or_the_repository(paths: list[str] | None) -> list[Bundle] | None:
    """``--in``; without it the reference dumps of the checkout, when it names any.

    The two generated reference documents count those dumps, so that regenerating
    them stays a one line command.  ``None`` still means that ``--in`` was asked
    for and is not usable.
    """
    if paths:
        return _dumps(paths)
    return reference_dumps()


def _used_algorithms(bundles: list[Bundle]) -> list[int]:
    """The algorithms the voices of these dumps use, smallest first.

    Factory slots do not count: the same 64 voices sit in every dump, and what
    one wants to know is what *this* file does with the algorithm.
    """
    return sorted(
        {
            voice.algorithm + 1
            for bundle in bundles
            for voice in bundle.voices
            if not bundle.is_factory_slot(voice)
        }
    )


def _show_parser(sub: argparse._SubParsersAction) -> None:
    """``show``: the inventory of a dump, or the sheets of one kind of entity."""
    show = sub.add_parser(
        "show",
        help="read a dump: the numbers of it, or the sheets of one kind of entity",
        description=(
            "Read one DX7II dump — an All-Data dump, a bank, a dump of a single voice —\n"
            "and report what it holds. Without a kind this is `summary`: what the file\n"
            "is, how much of it there is, what it lacks and the counts, and it lists\n"
            "nothing; one line per entity is `all`. With a kind it draws the sheets of\n"
            "that kind of entity, the SysEx messages of the file, or the count of a set\n"
            "of dumps, and the report is read-only: it never converts and never writes.\n"
        ),
        epilog=(
            "One dump, one subject: an input is one .syx file, and `counts` is the one\n"
            "kind that takes a list of them. The kinds are Yamaha's own blocks — voice is\n"
            "VMEM with the AMEM supplement beside it, or the VCED of a single voice dump,\n"
            "performance is PMEM, micro-tuning is MCT, key-scaling is FKS and system is\n"
            "SYS — and `other` collects any universal dump recognised by its LM\n"
            "identifier that has no kind of its own. `show FILE.syx` means `show\n"
            "summary FILE.syx`, and one line per entity is `show all FILE.syx`.\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    # the usage line names the word, not the eight kinds: the ten of them are 91
    # characters of metavar, which no line of the report has room for
    kinds = show.add_subparsers(dest="kind", metavar="KIND", required=True)

    summary = kinds.add_parser(
        "summary",
        help=_KIND_HELP["summary"],
        description=(
            "The numbers of one dump: what the file is, how much of it there is, "
            "what it does not hold, and the counts — performances by mode, the "
            "intonations in use, the voices distinct and referenced, the DX7II "
            "parameters set.  It lists nothing: one line per entity is `show all`, "
            "the full inventory is `show all`. `show FILE` is this kind."
        ),
    )
    summary.add_argument(
        "paths", nargs="+", metavar="FILE", help=_ONE_FILE + " (`counts` is the kind that takes a list)"
    )
    summary.set_defaults(func=cmd_show_summary)

    inventory = kinds.add_parser(
        "all",
        help=_KIND_HELP["all"],
        description=(
            "The complete inventory of one dump: the performance and voice lists, "
            "instrument data and the SysEx message table. For the numbers alone, "
            "use `show summary FILE`. For one entity's construction, use "
            "`show voice FILE --sheet` or `show performance FILE --sheet`."
        ),
    )
    inventory.add_argument(
        "paths",
        nargs="+",
        metavar="FILE",
        help=_ONE_FILE + " (`counts` is the kind that takes a list)",
    )

    inventory.set_defaults(func=cmd_show_all)

    for name in ("voice", "portability", "performance"):
        is_voice = name != "performance"
        portability = name == "portability"
        entity = kinds.add_parser(
            name,
            help=(
                _KIND_HELP["portability"] if portability else
                "one line per voice: slot, name, sound type, algorithm, usage, "
                "what a DX7 keeps and duplicate slots"
                if is_voice
                else "one line per performance: slot, name, key mode, the two "
                "voices, detune, balance and note shift"
            ),
            description=(
                "What loading a DX7 voice file can preserve from a voice: settings "
                "that already fit, values that change, and DX7II settings the file "
                "cannot store. Musical explanations come before parameter values. "
                "Only supplement settings away from factory defaults are listed; "
                "this is an assessment, not a comparison with a converted file. "
                "Pitch EG changes use the converter's default proportional mapping. "
                "-q prints one portability verdict per voice. "
                if portability else (
                    "One line per voice — slot, name, sound type, algorithm, "
                    "performance usage and duplicate slots. With supplements, the list "
                    "also shows what a DX7 keeps. Use -q for rows alone. "
                    "`show portability` explains what changes on a DX7. "
                    "`--sheet` draws the sheet of each voice "
                    "instead: the algorithm it uses, its carriers and feedback, and "
                    "the six operators with their pitch, level and envelope (four "
                    "rates and four levels each) — the ratio column is the "
                    "*effective* ratio, coarse times fine, and `vel` is the "
                    "velocity sensitivity of the operator beside the level it "
                    "modifies — plus what a reader has to know before believing the "
                    "numbers (rate scaling, EG bias, what a DX7 would do with "
                    "them), followed by the timing of each of the six operators. "
                    "The envelope belongs to the voice, so this is where "
                    "it is shown; see docs/instrument/envelope-generator.md.  "
                )
                if is_voice
                else (
                    "One line per performance — slot, name, key mode, and the two "
                    "voices, detune, balance and note shift, opened by one line that counts "
                    "them by key mode (and -q for the rows alone).  `--sheet` draws the sheet of each "
                    "performance instead: which voice plays which keys, and the DX7 "
                    "algorithm of every voice drawn as a block diagram.  Single, "
                    "dual and split performances all reduce to the algorithm of "
                    "voice A and, when it sounds, of voice B.  "
                )
            )
            + ("" if portability else _SHEET_NOTE)
            + (
                _PORTABILITY_NOTE if portability or is_voice else ""
            ),
        )
        entity.add_argument("paths", nargs=1, metavar="FILE", help=_ONE_FILE)
        entity.add_argument(
            "--slot",
            type=int,
            action="append",
            metavar="N",
            help=(
                "only voice N as the DX7II displays it (1-64); repeatable; in a "
                "single voice dump, the position in the file"
                if is_voice
                else "only performance slot N of its bank (1-32); repeatable"
            ),
        )
        entity.add_argument(
            "--name",
            default=None,
            metavar="TEXT",
            help=(
                f"only {'voice' if is_voice else 'performance'}s whose name contains TEXT (case insensitive; with "
                "--slot, both must match)"
            ),
        )
        if is_voice:
            # the word is the column's: `--name` matches `name`, `--type` matches
            # the sound type the row prints.  `--tag` would be the internal jargon
            # and `--sound` reads as "the sound of X"
            entity.add_argument(
                "--type",
                dest="sound_type",
                action="append",
                default=None,
                metavar="TYPE",
                help=(
                    "only voices whose sound type is TYPE (case insensitive; "
                    "repeatable, and then any of them) — one of the 17 words "
                    "`dxconvey instrument sound-type` lists, or one of the coarser "
                    "words of the catalogue (a family of them, see `instrument "
                    "sound-type`); a row prints the fine word"
                ),
            )
        if portability:
            entity.add_argument(
                "--all", action="store_true",
                help="include factory voice slots (not with --slot, --name or --type)",
            )
            entity.set_defaults(
                func=cmd_show_voice, portability=True, sheet=False,
                describe=False, plots=False,
            )
            continue
        entity.set_defaults(portability=False)
        entity.add_argument(
            "--all",
            action="store_true",
            help=(
                "include the slots that still hold the factory voice, which the "
                "default leaves out (not with a filter: --slot, --name, --type); "
                "list them as table rows"
                if is_voice
                else "include the empty performance slots, which the default "
                "leaves out (not with --slot or --name)"
            ),
        )
        detail = entity.add_mutually_exclusive_group()
        detail.add_argument(
            "--sheet",
            action="store_true",
            help=(
                "the sheet instead of the line: the six operator envelopes with "
                "their numbers"
                if is_voice
                else "the sheet instead of the line: which voice plays which keys, "
                "and the algorithm of each"
            ),
        )
        # Keep mutually exclusive actions adjacent: older argparse versions
        # otherwise render them as independent switches in the usage line.
        detail.add_argument(
            "--describe",
            action="store_true",
            help=(
                "explain the experimental sound estimate instead of drawing the sheet: the tag, one "
                "phrase of behaviour, the bytes behind every axis and what the file "
                "cannot say (docs/tool/sound-description.md).  The confidence after "
                "the tag says which of the two decided: `certain` when the name "
                "confirms the bytes' own reading, `plausible` when the bytes decided "
                "(there is no name, or the name is one they do not allow) and "
                "`name-only` when the name picked another reading they allow"
            ),
        )
        depth = entity.add_argument_group("the depth of the line and the sheet")
        if not is_voice:
            depth.add_argument(
                "--per-voice",
                action="store_true",
                help=(
                    "with --sheet: the fractional key scaling of a performance as "
                    "twelve panels, one per operator per voice, instead of the six "
                    "where the two curves share a panel"
                ),
            )
        if is_voice:
            depth.add_argument(
                "--plots",
                action="store_true",
                help=(
                    "draw one envelope figure per operator, in a 2 × 3 grid: six "
                    "figures at C4, sharing one time axis and one key-up, one second "
                    "after the slowest carrier reaches its sustain level (the sheet, "
                    "not --describe)"
                ),
            )
            depth.add_argument(
                "--glyphs",
                choices=tuple(glyphs.GLYPHS),
                default="braille",
                metavar="MODE",
                help=(
                    "with --plots: how the figures are drawn — braille (2 × 4 dots per "
                    "cell, the default), block (a half block per cell) or dot (three "
                    "thin marks per cell) — the last two are for a font without "
                    "Braille, and dot is the finer of them"
                ),
            )
        entity.set_defaults(func=cmd_show_voice if is_voice else cmd_show_performance)

    # `sysex`, not `layout`: the messages of a file are the SysEx messages it carries,
    # while `layout` is the word of the *memory* — the manuals' Memory Layout, and
    # `instrument memory map`.  One word, one thing.
    sysex = kinds.add_parser(
        "sysex",
        help="the SysEx messages of one dump: one row per message, with offsets",
        description=(
            "The SysEx messages of the file, in the order they arrive: one row per "
            "message, with its offset, its size, its format, its content and its "
            "checksum — what the dump is made of, before any of it is read.  One file, "
            "not the format: `instrument memory` says how the blocks of the family are "
            "made and how they stand to each other, and reads no dump."
        ),
    )
    sysex.add_argument("paths", nargs=1, metavar="FILE", help=_ONE_FILE)
    sysex.add_argument(
        "--slot",
        action="append",
        type=int,
        metavar="N",
        help="the layout of the messages, then the same table with the bytes of that "
             "entity beside each row: one voice of a bank or of a voice dump, or one "
             "performance when the dump holds no voice.  Repeats",
    )
    sysex.add_argument(
        "--op",
        type=int,
        default=1,
        metavar="K",
        help="with --slot: which of the six operators the operator table carries "
             "(1-6, default: 1)",
    )
    sysex.set_defaults(func=cmd_show_sysex)

    counts = kinds.add_parser(
        "counts",
        help="one count per dump, for a list of them: how much a set of banks holds",
        description=(
            "One row per dump — performances, dual, single, split, distinct voices "
            "— and the totals: how much a set of banks holds, to be audited.  The "
            "only kind that takes several files, or a directory of them.  A path "
            "that does not exist is refused; a file that is there but cannot be "
            "read is named and left out, and the rest are still counted."
        ),
    )
    counts.add_argument(
        "paths", nargs="+", metavar="FILE", help="a .syx file, or a directory of them"
    )
    counts.set_defaults(func=cmd_show_counts)

    for name in ("micro-tuning", "key-scaling", "system", "other"):
        records = kinds.add_parser(
            name,
            help=f"list the records of {name} in a dump",
            description=(
                f"{_KIND_HELP[name].capitalize()}. Each record is named with its "
                "offset and its size, and with the verdict on the checksum the file "
                "carries. "
                + (
                    "The twenty MIDI settings of a system set-up are read, with their "
                    "ranges and their factory values; the rest of that record is not, "
                    "and the command says which part it reads."
                    if name == "system"
                    else "Micro-tuning positions and deviations are decoded when "
                    "the record is supported; unread records are explicitly named."
                    if name == "micro-tuning"
                    else "Fractional key-scaling records are listed here; decoded "
                    "curves are used by the applicable performance sheets."
                    if name == "key-scaling"
                    else "The bytes are not decoded, and the command says so "
                    "instead of printing numbers it does not read."
                )
                + (
                    " These are the fractional key scaling (FKS) records of a "
                    "dump, not the keyboard level scaling of one operator: "
                    "`dxconvey instrument scaling` models that."
                    if name == "key-scaling"
                    else ""
                )
            ),
        )
        records.add_argument("paths", nargs=1, metavar="FILE", help=_ONE_FILE)
        records.set_defaults(func=cmd_show_records, group=name)


class _Parser(argparse.ArgumentParser):
    """Argparse, with the mistakes answered in the tool's own words.

    ``argparse`` reports an option a kind does not take with the usage block of
    the *root* parser — three lines about commands, when the mistake is about an
    option — and never says which kind takes it.  Which kind owns an option is
    written in the parser that defines it, so the answer is derived from the
    parser (`_option_owners`) and not kept in a table that can fall behind.  The
    same holds for the other two mistakes of the same family, an option nobody
    declares and a word the kind does not take: they are
    answered by naming the thing that is wrong and the page that lists the rest,
    never with the usage block.
    """

    #: the root parser, so a mistake can ask the invoked kind what it takes.
    top: argparse.ArgumentParser | None = None

    #: option string -> the ``command kind`` that defines it, in parser order.
    owners: dict[str, list[str]] = {}
    #: every command path of the parser, ``show summary`` included: the ones that
    #: define no option of their own are not in ``owners``
    paths: set[str] = set()
    #: the command line as `main` normalised it, for the suggested command.
    argv: list[str] = []

    def error(self, message: str) -> None:
        answer = _mistake(
            message, self.owners, self.argv, self.paths, self.top or self
        )
        if answer is None:
            super().error(message)  # the usage block, as argparse wants it
        sys.stderr.write(answer)
        raise SystemExit(2)


def _option_owners(parser: argparse.ArgumentParser) -> dict[str, list[str]]:
    """Which ``command kind`` defines each option, read from the parser itself."""
    owners: dict[str, list[str]] = {}

    def walk(node: argparse.ArgumentParser, trail: list[str]) -> None:
        name = " ".join(trail) or "dxconvey"
        for action in node._actions:
            for option in action.option_strings:
                if option in ("-h", "--help"):
                    continue
                names = owners.setdefault(option, [])
                if name not in names:
                    names.append(name)
        table = _subparsers(node)
        if table is not None:
            for sub_name, sub in table.choices.items():
                walk(sub, trail + [sub_name])

    walk(parser, [])
    return owners


def _command_paths(parser: argparse.ArgumentParser) -> set[str]:
    """Every command path of the parser, the kinds that own no option included."""
    paths = {"dxconvey"}

    def walk(node: argparse.ArgumentParser, trail: list[str]) -> None:
        table = _subparsers(node)
        if table is None:
            return
        for name, sub in table.choices.items():
            paths.add(" ".join(trail + [name]))
            walk(sub, trail + [name])

    walk(parser, [])
    return paths


def _node_at(
    parser: argparse.ArgumentParser, path: str
) -> argparse.ArgumentParser | None:
    """The parser of one command path, or ``None`` when the path is not one."""
    node = parser
    for word in path.split()[1:] if path.startswith("dxconvey") else path.split():
        table = _subparsers(node)
        if table is None or word not in table.choices:
            return None
        node = table.choices[word]
    return node


def _takes_one_dump(node: argparse.ArgumentParser | None) -> bool:
    """Whether the kind reads exactly one file: ``show voice``, and not the rest."""
    if node is None:
        return False
    files = [
        action
        for action in node._actions
        if not action.option_strings and action.metavar == "FILE"
    ]
    return len(files) == 1 and files[0].nargs in (1, "?")


#: the one kind that takes a list of dumps: the sentence of every kind that
#: reads one names it, and it is named here once
_LIST_KIND = "show counts"

#: argparse's two ways of saying that something is wrong with the words of the
#: line: a word nobody takes, and a value the kind cannot do without
_STRAY = "unrecognized arguments: "
_REQUIRED = "the following arguments are required: "


def _diagnostic_token(token: str, prefix: str = "dxconvey: ", *, quoted: bool = True) -> str:
    """Keep a token intact when it fits, otherwise mark the omitted prefix."""
    room = REPORT_WIDTH - len(prefix)
    shown = repr(token) if quoted else token
    if len(shown) <= room:
        return shown
    # Keep the filename and extension, including for a single oversized basename.
    if quoted:
        return shown[0] + "…" + shown[-(room - 2):]
    return "…" + shown[-(room - 1):]


def _stray_argument(
    token: str,
    invoked: str,
    paths: set[str],
    parser: argparse.ArgumentParser,
) -> str:
    """The sentence for a word on the line that the invoked command does not take.

    Three shapes, because three are the things a word can be: an option nobody
    declares, a second path where the kind reads one (the musician's mistake:
    `show voice a.syx b.syx`), and any other word (`docs cli extra`).  None of
    them is answered with the usage block of the root parser, and all of them
    stay inside the report width.
    """
    kind = invoked if invoked in paths else "dxconvey"
    page = f"`dxconvey {kind} -h`" if kind != "dxconvey" else "`dxconvey -h`"
    if kind == "show voice" and token == "--why":
        return _fill(
            "dxconvey: --why has been replaced by `dxconvey show portability FILE`; "
            "use the same --slot, --name or --type filters", REPORT_WIDTH,
        ) + "\n"
    if token.startswith("-"):
        return (
            _fill(f"dxconvey: {token} is not an option of `{kind}`", REPORT_WIDTH)
            + f"\n  {page} lists the options it takes\n"
        )
    if _takes_one_dump(_node_at(parser, kind)) and Path(token).is_file():
        prefix = "  the second file was "
        return (
            _fill(
                f"dxconvey: `{kind}` reads one dump at a time: `{_LIST_KIND}` is the "
                "kind that takes several files",
                REPORT_WIDTH,
            )
            + f"\n{prefix}{_diagnostic_token(token, prefix, quoted=False)}\n"
        )
    shown = _diagnostic_token(token, "  ")
    return (
        _fill(f"dxconvey: `{kind}` does not take {shown}", REPORT_WIDTH)
        + f"\n  {page} says what it takes\n"
    )


def _mistake(
    message: str,
    owners: dict[str, list[str]],
    argv: list[str],
    paths: set[str],
    parser: argparse.ArgumentParser,
) -> str | None:
    """The sentence for a mistake in the command line, or ``None``.

    The cases, each with the answer that says where the thing belongs: an option
    of the command line itself (``-q``, which comes before the verb), an option
    of another kind of the same command (with the corrected command), an option
    of another command altogether, the words no kind takes — an option nobody
    declares, a second path where the kind reads one, a stray word — and a value
    the kind cannot do without.
    """
    if message.startswith(_REQUIRED):
        needed = message[len(_REQUIRED) :]
        invoked = _invoked_path(argv, paths)
        kind = invoked if invoked in paths else "dxconvey"
        page = f"`dxconvey {kind} -h`" if kind != "dxconvey" else "`dxconvey -h`"
        return (
            _fill(f"dxconvey: `{kind}` needs {needed}", REPORT_WIDTH)
            + f"\n  {page} says what it takes\n"
        )
    if not message.startswith(_STRAY):
        return None
    invoked_path = _invoked_path(argv, paths)
    for token in message[len(_STRAY) :].split():
        if invoked_path in ("show voice", "show performance") and token.split("=", 1)[0] == "--velocity":
            return _fill(
                "dxconvey: --velocity is available only in `dxconvey instrument envelope`; "
                "use --in FILE --op N to study an operator from a dump", REPORT_WIDTH,
            ) + "\n"
        if token not in owners:
            return _stray_argument(token, invoked_path, paths, parser)
        where = owners[token]
        if where == ["dxconvey"]:
            rest = [word for word in argv if word != token]
            return (
                f"dxconvey: {token} comes before the verb\n"
                f"  {' '.join(['dxconvey', token, *rest])}\n"
            )
        if len(where) == 1:
            whose = f"an option of `{where[0]}`"
        else:
            whose = (
                "an option of "
                + ", ".join(f"`{name}`" for name in where[:-1])
                + f" and `{where[-1]}`"
            )
        # what was asked for, when the line names a subject of the same command, so
        # the answer can say "not of" it instead of leaving the reader to compare
        invoked = invoked_path
        if invoked and invoked != where[0]:
            whose += f", not of `{invoked}`"
        # one width for every sentence of the tool, and the kind names in backticks
        # are held out of the wrap: the mistake is answered with the corrected
        # command, and a command split in two cannot be copied.  That is why
        # the corrected line below is the one place that is **not** wrapped: it holds
        # several tokens, so on a long path it passes the width on purpose.
        answer = _fill(f"dxconvey: {token} is {whose}", REPORT_WIDTH)
        answer += "\n"
        words = where[0].split()
        command, tail = words[0], words[1:]
        # the corrected command is shown only when it would read the same file:
        # a suggestion about a directory would be a wrong command
        depth = len(invoked.split()) if invoked else 1
        rest = argv[depth:]
        if tail and argv[:1] == [command] and any(Path(word).is_file() for word in rest):
            suggested = ["dxconvey", command, *tail, *rest]
            answer += "  " + " ".join(suggested) + "\n"
        return answer
    return None

def _invoked_path(argv: list[str], paths: set[str]) -> str:
    """The subject the line actually names: the longest command path of the parser."""
    best = ""
    for name in paths:
        words = name.split()
        if len(words) > len(best.split()) and argv[: len(words)] == words:
            best = name
    return best


#: the short line of the kind on the verb's page, the page of the kind itself —
#: what the file is, that it is generated, and the command that makes it again,
#: the last only truthful because a page regenerated by hand goes stale without
#: saying so — and the path the file lives at, which is the one place the
#: binding of a document to its path is declared: `docs check` reads it here.
_DOCUMENTS = (
    (
        "cli",
        "the whole command line (docs/tool/cli.md)",
        "The reference of the command line: every verb, every kind and every "
        "option, read from the parser itself, so the page and the tool cannot "
        "diverge.  It is the file `docs/tool/cli.md`, generated with "
        "`dxconvey docs cli > docs/tool/cli.md`: this page is never edited by "
        "hand, and a verb or an option that the parser does not declare is not "
        "in it.",
        "docs/tool/cli.md",
    ),
    (
        "algorithms",
        "the 32 algorithms (docs/instrument/dx7-algorithms.md)",
        "One sheet per algorithm: the routing box with its carriers and "
        "modulators, the formula in FM terms, and the voices of a set of dumps "
        "that use it.  It is the file `docs/instrument/dx7-algorithms.md`, "
        "generated with `dxconvey docs algorithms > "
        "docs/instrument/dx7-algorithms.md`; with no `--in` the counts come "
        "from the reference dumps the checkout names, if any, and the document "
        "says so where they are missing.",
        "docs/instrument/dx7-algorithms.md",
    ),
    (
        "tuning",
        "the intonations (docs/instrument/microtuning.md)",
        "The eleven micro tuning presets and the cents Yamaha publishes — the "
        "table the performance record does not carry — with the performances "
        "of a set of dumps that select each one.  It is the file "
        "`docs/instrument/microtuning.md`, generated with `dxconvey docs tuning "
        "> docs/instrument/microtuning.md`; with no `--in` the counts come from "
        "the reference dumps, and the document says so where they are missing.",
        "docs/instrument/microtuning.md",
    ),
)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="dxconvey",
        description=(
            "Read a DX7II SysEx dump (voices, performances, supplements), report "
            "what it holds, convert it to DX7 banks, or say what a software target "
            "must be told to play a performance. `show` reads a dump, `instrument` "
            "answers on the machine and on the words a sound is named with — its "
            "kinds are on the line below — and `convert` writes; `recipe` prints a "
            "sheet and writes nothing. "
            "One dump at a time — an input is one .syx file.\n\n"
            "The file alone is the shortest command there is: `dxconvey FILE.syx` is "
            "`show summary FILE.syx`, and `dxconvey convert FILE.syx` writes the DX7 "
            "cartridge beside the dump. `dxconvey VERB -h` is the page of a verb, and "
            "`dxconvey help VERB` prints the same one."
        ),
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help=(
            "one row per item instead of the sheet, in every verb that has a "
            "sheet; where the output is already rows it changes nothing"
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")
    _family(sub, "a dump (takes one .syx file)")
    _show_parser(sub)

    _family(sub, "the instrument (no dump needed)")
    instrument = sub.add_parser(
        "instrument",
        help="what the machine does, and how a sound is named: memory, algorithm, "
        "tuning, envelope, scaling, lfo, description, behaviour, sound-type",
        description=(
            "Answer on the instrument itself, whatever dump one owns. Nothing is read:\n"
            "the answer is the same for every file, which is why no file is asked for.\n"
            "\n"
            "The kinds are the machine's own parts — its memory, the routing of the 32\n"
            "algorithms, the thirteen intonations, the envelope of one operator, the key\n"
            "scaling of one operator, and the LFO — and, last, the words the tool names a\n"
            "sound with: a tag of imitation, a phrase of behaviour and the confidence\n"
            "that says who decided, with the law behind the words: `behaviour` for the\n"
            "fourteen axes, `sound-type` for the cells that turn them into a tag, `description`\n"
            "for the vocabulary and the work flow that holds them together.  Each one\n"
            "answers with no option at all: it prints\n"
            "the instrument's own default.  The envelope and the key scaling are\n"
            "arithmetic, so their answer is in seconds and decibels, which no manual\n"
            "prints; the options are the parameters of the model (`--rates`,\n"
            "`--left-depth`, `--wave`), a seed read from a dump (`--in`, `--slot`), or\n"
            "the figure (`--plot`).\n"
            "\n"
            "The answers are the six-operator line's own, and each one opens by saying\n"
            "which machine it is about: `[both]`, or `[DX7II only]` for the thirteen\n"
            "intonations, which the DX7 does not have.  Inside a sheet, a line that holds\n"
            "on one machine only carries its own tag — the LFO of a voice, for instance,\n"
            "is one per instrument on a DX7 and one per voice on a DX7II."
        ),
        epilog=(
            "A dump is a different question: `dxconvey show FILE.syx` says what a file\n"
            "holds, and it is where a voice of a file is measured — the sheet of a\n"
            "voice, with its six envelopes, is `show voice --sheet`."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    instrument_kinds = instrument.add_subparsers(
        dest="kind", metavar="KIND", required=True
    )
    memory = instrument_kinds.add_parser(
        "memory",
        help="what a voice, a performance and a file are made of",
        description=(
            "The structure of the instrument, in Yamaha's own words: a DX7 voice is "
            "**Voice data** — the six operators, the pitch EG, the algorithm, the "
            "LFO, the name — and a DX7II voice is the same Voice data with **Voice "
            "Effect data** beside it, the 35 bytes a DX7 kept once for the whole "
            "instrument (DX7II FD/D Owner's Manual, p. 53).  A performance names two "
            "of the 64 voices and carries no voice of its own.  `data` — Yamaha's own "
            "phrase, the manual's appendix «is organised by data type» — says which "
            "data types each file of the family carries, and what this tool does with "
            "the TX802's performance bank.  No dump is read: the answer is the same for "
            "every file, which is why the command takes none."
        ),
    )
    memory.add_argument(
        "topic",
        nargs="?",
        metavar="KIND",
        help="voice, performance, data or map (default: all four)",
    )
    memory.add_argument(
        "--details",
        action="store_true",
        help="one row per parameter, with the offset and the mask it lives in, in the "
             "blocks that are byte packed",
    )
    memory.set_defaults(func=cmd_memory)

    algorithm = instrument_kinds.add_parser(
        "algorithm",
        help="print the reference sheet of the 32 DX7 algorithms",
        description=(
            "Print the routing of the DX7 algorithms of the six-operator line — "
            "DX7, DX7S, DX7II and TX802 carry the same 32, unchanged: carriers, "
            "modulators, feedback, a Unicode block diagram and the notes on how "
            "each one sounds. The four-operator machines (DX9, DX21, TX81Z and the "
            "rest) have eight algorithms of their own, which are out of scope. "
            "With --in the sheets also say which voices of that dump use them — the "
            "slots still holding the factory INIT voice do not count."
        ),
    )
    algorithm.add_argument(
        "numbers",
        nargs="*",
        type=str,
        metavar="N",
        help="algorithm numbers 1..32, also as a comma separated list (default: all)",
    )
    algorithm.add_argument(
        "--in",
        dest="source",
        action="append",
        metavar="PATH",
        help=(
            "the one dump (.syx file) to say who uses these algorithms: the sheet "
            "says what one file does with it"
        ),
    )
    algorithm.add_argument(
        "--used",
        action="store_true",
        help="only the algorithms the dump of --in uses (needs --in)",
    )
    algorithm.set_defaults(func=cmd_algorithm)

    tuning = instrument_kinds.add_parser(
        "tuning",
        help="the intonations a performance can select, or the intonation of one voice",
        description=(
            "The thirteen intonations a performance can select — the eleven presets "
            "Yamaha built in and the two user memories beside them — drawn the way a "
            "performance sheet draws them: the notes of the octave with their "
            "deviation from equal temperament. The cent values are Yamaha's own "
            "(TX802 owner's manual, Micro Tuning Data Table); the presets the manual "
            "never tabulated say so, and the two user memories hold no published "
            "values. A performance carries the selection; a dump may also contain "
            "separate tuning-data messages. `tuning voice` answers the other half "
            "of the question: how far the carriers of *one voice* are from equal "
            "temperament, in the language of docs/instrument/detune.md §8 — in "
            "tune, chorused, off the grid, not on the keyboard."
        ),
    )
    tuning_kinds = tuning.add_subparsers(
        dest="tuning_kind", metavar="{presets,voice}", required=True
    )
    tunings = tuning_kinds.add_parser(
        "presets",
        help=f"{dx7.DX7II_ONLY} the thirteen intonations, with their cent values",
        description=(
            "The thirteen intonations, one sheet each: the notes of the octave "
            "with their deviation from equal temperament, and — with --in — which "
            "performances of that dump select them, the factory INIT performances "
            "not counting."
        ),
    )
    tunings.add_argument(
        "presets",
        nargs="*",
        type=str,
        metavar="N",
        help="preset numbers 1..13, also as a comma separated list (default: all)",
    )
    tunings.add_argument(
        "--in",
        dest="source",
        action="append",
        metavar="PATH",
        help=(
            "the one dump (.syx file) to count what its performances select (a list "
            "of dumps is `docs tuning --in`)"
        ),
    )
    tunings.add_argument(
        "--used",
        action="store_true",
        help="only the intonations the dump of --in uses (needs --in)",
    )
    tunings.add_argument(
        "--plot",
        action="store_true",
        help=(
            "with all thirteen: draw the thirteen figures instead of one comparison "
            "table of their cents"
        ),
    )
    tunings.set_defaults(func=cmd_tuning_presets)

    tuning_voice = tuning_kinds.add_parser(
        "voice",
        help="how far the carriers of one voice are from equal temperament",
        description=(
            "Measure the carriers of one voice against the tempered grid, in the "
            "language of docs/instrument/detune.md §8: in tune, chorused, off the "
            "grid, not on the keyboard.  The fields whose unit nobody has measured "
            "are reported as notes instead of folded into the number."
        ),
    )
    tuning_voice.add_argument("paths", nargs=1, metavar="FILE", help=_ONE_FILE)
    tuning_voice.add_argument(
        "--slot",
        type=int,
        required=True,
        metavar="N",
        help="the voice N as the DX7II displays it, 1-64",
    )
    tuning_voice.add_argument(
        "--key",
        type=int,
        default=None,
        metavar="N",
        help=(
            f"the MIDI note the cents are measured at (default: "
            f"{intonation.REFERENCE_KEY}, middle C): a fixed carrier does not "
            "follow the keyboard, and a detune is wider in the bass, so the key "
            "is part of the number"
        ),
    )
    tuning_voice.add_argument(
        "--snap",
        type=float,
        default=None,
        metavar="CENTS",
        help=(
            "how far a carrier may sit from the nearest tempered partial before "
            f"the voice is called off the grid (default: {intonation.OFF_CENTS:g} "
            f"cent); the in-tune threshold is {intonation.TUNE_CENTS:g} cent and "
            "is not settable -- it is what a listener hears as one pitch"
        ),
    )
    tuning_voice.set_defaults(func=cmd_tuning_voice)

    eg = instrument_kinds.add_parser(
        "envelope",
        help="how long an envelope lasts, in seconds, and what it looks like",
        description=(
            "Run one DX7 envelope (four rates, four levels) through the timing "
            "model of docs/instrument/envelope-generator.md and print the duration "
            "of every segment.  With no numbers it is the init voice's envelope; "
            "with --rates and --levels it is the envelope you write; with --in it "
            "is an operator of a dump.  With --plot it also draws the curve.  Give "
            "--levels more than once to put several curves in one figure."
        ),
    )
    eg.add_argument("--rates", action="append", metavar="R1,R2,R3,R4", help="four rates 0-99 (0 = slowest); one number is used four times")
    eg.add_argument("--levels", action="append", metavar="L1,L2,L3,L4", help="four levels 0-99 (0 = silence)")
    _voice_selector(eg)

    key = eg.add_argument_group("the key and the velocity")
    key.add_argument("--output-level", type=int, default=None, metavar="N", help="operator output level 0-99 (default 99, or the operator's)")
    key.add_argument("--rate-scaling", type=int, default=None, metavar="N", help="keyboard rate scaling 0-7 (default 0, or the operator's)")
    key.add_argument("--note", type=int, default=60, metavar="N", help="MIDI note played, for the rate scaling (default 60, middle C)")
    key.add_argument("--velocity", type=int, default=None, metavar="N", help="MIDI velocity 0-127: apply the key-velocity offset (default: none, the stored output level)")
    key.add_argument("--kvs", type=int, default=None, metavar="N", help="key velocity sensitivity 0-7 (default: the operator's with --in; required with --rates/--levels)")

    stretch = eg.add_argument_group("the stretch")
    when = stretch.add_mutually_exclusive_group()
    when.add_argument("--sustain", type=float, default=None, metavar="SECONDS", help="how long the key stays down after L3 is reached (default 2)")
    when.add_argument("--hold", type=float, default=None, metavar="SECONDS", help="key up this long after the key went down (instead of --sustain)")

    figure_group = eg.add_argument_group("the figure")
    _figure_options(
        figure_group,
        plot="draw the curve as well (Braille characters)",
        axis=envelope.AXES,
        width="width in characters (default 80)",
        height="height in rows (default 16)",
    )
    figure_group.add_argument(
        "--window",
        type=float,
        default=None,
        metavar="SECONDS",
        help="with --plot: the first SECONDS of the envelope instead of the whole of "
        "it, so that a long one can be read — the table still names every segment",
    )
    eg.set_defaults(func=cmd_envelope)

    kls = instrument_kinds.add_parser(
        "scaling",
        help="how loud an operator is along the keyboard (keyboard level scaling)",
        description=(
            "Run the keyboard level scaling of one operator — break point, left and "
            "right depth, left and right curve — through the model of "
            "docs/instrument/keyboard-level-scaling.md and print the level it takes "
            "away or adds on every key.  With no numbers it is the init voice's "
            "operator, which scales nothing; with the flags it is the operator you "
            "write; with --in it is an operator of a dump.  `--curves` draws one "
            "curve of each shape instead, at the depth of 99.  With --plot it also draws the "
            "map, as a staircase, because the scaling steps every three keys and "
            "never between them.  This is the keyboard level scaling (KLS) of one "
            "operator, not the fractional key scaling (FKS) records a DX7II dump can "
            "carry: those are `show key-scaling FILE.syx`."
        ),
    )
    _voice_selector(kls, seed=_SEED_SCALING)
    kls.add_argument("--break-point", type=int, default=None, metavar="N", help="break point 0-99: 0 is A0 and 39 is C4, the value the DX7 ships with (default 39)")
    kls.add_argument("--left-depth", type=int, default=None, metavar="N", help="left depth 0-99: how far the scaling goes below the break point")
    kls.add_argument("--right-depth", type=int, default=None, metavar="N", help="right depth 0-99: how far it goes above")
    kls.add_argument("--left-curve", default=None, metavar="NAME", help="left curve: -LIN, -EXP, +EXP, +LIN or 0-3 (default -LIN); a sign is quoted, because the shell and argparse read it as an option: --left-curve=-LIN")
    kls.add_argument("--right-curve", default=None, metavar="NAME", help="right curve, the same choices; a sign is quoted: --right-curve=+EXP")
    kls.add_argument("--curves", action="append", metavar="NAME", help="one curve to draw, or 'all' for the four shapes; may be repeated, and a sign is quoted: --curves=-LIN")
    kls.add_argument("--output-level", type=int, default=None, metavar="N", help="operator output level 0-99 (default 99, or the operator's)")
    kls.add_argument("--note", type=int, default=None, metavar="N", help="read one key 0-127 instead of the table")

    slope = kls.add_argument_group("the slope")
    slope.add_argument("--slope", action="store_true", help="instead of the map: what an octave of each curve is worth, against its depth")
    slope.add_argument("--octaves", type=int, default=None, metavar="N", help="with --slope: how many octaves from the break point (default 1)")

    _figure_options(
        kls.add_argument_group("the figure"),
        plot="draw the map as well (Braille characters)",
        axis=("db", "level"),
        width="width in characters (default 80)",
        height="height in rows (default 13)",
    )
    kls.set_defaults(func=cmd_scaling)

    low = instrument_kinds.add_parser(
        "lfo",
        help="the LFO: its six waveforms, what a speed is worth, and the delay",
        description=(
            "Describe the low frequency oscillator as the model of "
            "docs/instrument/lfo.md computes it: the six waveforms of the voice "
            "byte, the speed 0-99 in hertz (the table hexter carries, from "
            "measurements of a real DX7, with Dexed's beside it), the delay — the "
            "modulation is held at zero and then comes in over a ramp — the two "
            "depths, the key sync bit and the single/multi mode of a DX7II.  With "
            "no kind it is the reference of the six waveforms and of the two depths, "
            "and it points at the two laws: `rates` for the speed against its "
            "frequency, `ramps` for the delay against its two phases.  `voice` is "
            "the LFO of one voice of a dump — the only place a file can say what a "
            "voice does with it."
        ),
    )
    lfo_kinds = low.add_subparsers(
        dest="lfo_kind", metavar="{waves,rates,ramps,voice}", required=True
    )

    def figure_options(
        parser: argparse.ArgumentParser,
        window: bool = True,
        plot_help: str = "draw the curve as well (Braille characters)",
    ) -> None:
        """The LFO's figure: the shared implementation, with its own window.

        The geometry is the LFO's own — 72 cells for one shape and 45 per panel in
        the grid, 11 rows and 8 — which is why the three sentences are written
        here and only here.
        """
        _figure_options(
            parser,
            plot=plot_help,
            window=window,
            width="with --plot: width in characters (72 for one figure, 45 per "
            "panel in the grid of shapes)",
            height="with --plot: height in rows (11 for one figure, 8 per panel "
            "in the grid of shapes)",
            table="with --plot: the figure only",
        )

    def voice_flags(parser: argparse.ArgumentParser) -> None:
        """What a voice draws: its wave, or another of the six, at another speed."""
        parser.add_argument("--wave", action="append", metavar="NAME", help="one waveform to draw, or 'all' for the six; may be repeated")
        parser.add_argument("--speed", type=int, default=None, metavar="N", help="the LFO speed 0-99 (default: the voice's, or 35 without a voice)")
        parser.add_argument("--delay", type=int, default=None, metavar="N", help="the LFO delay 0-99 (default: the voice's, or 0 without a voice)")

    waves_cmd = lfo_kinds.add_parser(
        "waves",
        help="the six waveforms of the voice byte, at a speed and a delay",
        description=(
            "The six waveforms the voice byte can name, drawn at a speed and a "
            "delay: triangle, saw down, saw up, square, sine, sample & hold."
        ),
    )
    voice_flags(waves_cmd)
    figure_options(waves_cmd)
    waves_cmd.set_defaults(func=cmd_lfo, lfo_kind="waves")

    rates_cmd = lfo_kinds.add_parser(
        "rates",
        help="the speed 0-99 against its frequency",
        description=(
            "The law of the speed: what each of the hundred values of the speed "
            "byte is worth in hertz, from the table measured on a real DX7."
        ),
    )
    figure_options(rates_cmd, window=False)
    rates_cmd.set_defaults(func=cmd_lfo, lfo_kind="rates")

    ramps_cmd = lfo_kinds.add_parser(
        "ramps",
        help="the delay against its two phases",
        description=(
            "The law of the delay: for each value of the delay byte, how long the "
            "modulation is held at zero and how long the ramp that follows lasts."
        ),
    )
    ramps_cmd.add_argument("delays", nargs="*", metavar="DELAY", help="the delays 0-99 to show (default: all of them; required for --plot)")
    figure_options(
        ramps_cmd,
        window=False,
        plot_help="draw curves for the selected DELAYs (requires at least one)",
    )
    ramps_cmd.set_defaults(func=cmd_lfo, lfo_kind="ramps")

    lfo_voice = lfo_kinds.add_parser(
        "voice",
        help="the LFO of one voice of a dump",
        description=(
            "The LFO of one voice: its waveform, speed, delay, the two depths, the "
            "key sync bit and the single/multi mode, with the figure of the "
            "modulation it produces."
        ),
    )
    lfo_voice.add_argument("paths", nargs=1, metavar="FILE", help=_ONE_FILE)
    _voice_selector(lfo_voice, source=False, operator=False)
    voice_flags(lfo_voice)
    figure_options(lfo_voice)
    lfo_voice.set_defaults(func=cmd_lfo, lfo_kind="voice")

    description_kind = instrument_kinds.add_parser(
        "description",
        help="how a voice is described, in words: the tag, the behaviour, the confidence",
        description=(
            "How `show voice FILE --describe` explains the experimental sound label: "
            "the bytes give the **behaviour** — fourteen axes, one phrase "
            "(`BEHAVIOUR slow swell, no end, harmonic …`) — and the behaviour with the "
            "name of the voice gives the **tag**, which is an imitation of a sound and "
            "not a statement of what the voice *is* (`SOUND TYPE strings · "
            "name-only`).  It is the loudest claim the tool makes about a sound, so here "
            "is what it rests on: the seventeen tags with their definitions, the "
            "fourteen behaviour axes, the three bands every sentence belongs to — "
            "derived from the bytes, cited from a verified text, or not sayable at all — "
            "and the three words of confidence.\n"
            "\n"
            "The tag never says what a voice *is*: it says which sound it imitates, and "
            "a name the bytes do not allow loses to the bytes.  Brightness and density "
            "are proxies of the parameters, not measurements; nothing here replaces "
            "listening.  The thresholds and the evidence of every axis are "
            "docs/tool/sound-taxonomy.md §4, the shape of the narrative is "
            "docs/tool/sound-description.md."
        ),
    )
    description_kind.set_defaults(func=cmd_description)

    behaviour_kind = instrument_kinds.add_parser(
        "behaviour",
        help="the fourteen axes of behaviour, and the rule behind every word",
        description=(
            "The law of the model behind `BEHAVIOUR`: the fourteen axes, what each one "
            "measures in the bytes, and the threshold that turns the number into the word "
            "(`attack` is `instant` when the smallest R1 of the carriers is 60 or more, "
            "`slow` below 35).  Every word of a sheet comes from here, so nothing in the "
            "description is an impression: the same voice is described the same way every "
            "time it is read.  It also says how the fourteen become one line — the order "
            "of the parts, the 65 characters, the axes that appear only as exceptions.\n"
            "\n"
            "What the axes do not say is in `instrument description`: which sentences are "
            "derived from the bytes, which are cited, and which nothing published can say.  "
            "With `-q`, the fourteen names alone, one per line."
        ),
    )
    behaviour_kind.add_argument(
        "--verbose",
        action="store_true",
        help=(
            "add the table read the other way: each word of each axis, the cells it "
            "selects and the tag they read — computed from the same cells, so it cannot "
            "disagree with the table above"
        ),
    )
    behaviour_kind.set_defaults(func=cmd_behaviour)

    type_kind = instrument_kinds.add_parser(
        "sound-type",
        help="how the tag is decided: the cells, the neighbourhood, the name",
        description=(
            "The rule behind `SOUND TYPE`: two kinds of evidence meet here and they are not "
            "equal.  The **bytes** have the last word on which readings are possible — the "
            "cells of this table, one per combination of behaviour axes, each with the "
            "sentence that justifies it — and a **name** can only choose among the tags the "
            "cell allows.  A name that asks for anything else loses to the bytes, and the "
            "sheet says so.\n"
            "\n"
            "It also prints the neighbourhood of every cell, the words a name is read by "
            "(the seventeen dictionaries, with the subtype words searched first) and the "
            "three confidences with what each one costs.  With `-q`, the seventeen tag "
            "names, one per line.  The axes the cells rest on are `instrument behaviour`; "
            "the vocabulary and the work flow are `instrument description`."
        ),
    )
    type_kind.add_argument(
        "--verbose",
        action="store_true",
        help=(
            "add the table read the other way: for each of the seventeen tags, the cells "
            "that give it first, with the axes their reading depends on — and the five "
            "that no cell gives, which only a name can ask for"
        ),
    )
    type_kind.set_defaults(func=cmd_sound_type)

    _family(sub, "the output (writes files)")
    convert = sub.add_parser(
        "convert",
        usage=CONVERT_USAGE,
        # the description and the epilog are wrapped where they are written, because
        # the epilog is a table of kinds and argparse would fill it into one paragraph;
        # the help of each option is still wrapped by argparse, which is where it must be
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="convert DX7II voices for a DX7 and report what changes or cannot be carried over",
        description=textwrap.fill(
            "Carry a DX7II dump to a DX7: 32-voice banks, a package with the "
            "banks and source, individual voice files, or one folder "
            "per performance. The DX7 voice keeps the "
            "shared voice data; conversion remaps amplitude modulation sensitivity "
            "(AMS) and rescales the pitch EG. The report identifies settings not "
            "represented in the DX7 voice file. DX7 function settings can be recorded "
            "or written separately, but remain instrument-wide. Existing output files "
            "are never overwritten.",
            78,
        ),
        epilog="\n".join(
            [textwrap.fill(_CONVERT_SHAPES, 78), "", "the kinds:"]
            + _kind_blocks(indent="  ")
        ),
    )
    convert.add_argument(
        "words",
        nargs="*",
        metavar="KIND FILE",
        help="the kind of answer, then one .syx file; with the file alone the answer "
             "is `banks`, the cartridge",
    )
    convert.add_argument(
        "-o",
        "--out",
        type=Path,
        help="where to write: default a folder named after the dump with `-dx7` "
             "beside it, which is never overwritten",

    )
    convert.add_argument(
        "--bank-id",
        dest="bank_id",
        type=int,
        metavar="N",
        help="number the banks from N, the way MiniDexed reads them off the card: "
        "`000007_bank_1-32.syx`, the second bank taking N+1. The number is part of "
        "the name, so it is the bank a tone generator selects; see "
        "docs/tool/targets.md",
    )
    convert.add_argument(
        "--function-params",
        type=str,
        default=DEFAULT_FUNCTION_PARAMS,
        help="DX7 settings stored at instrument level, not in voice files: register "
             "(default: list settings in reports), sysex (also write parameter-change "
             "one 14-message file per setting), off (omit shared settings "
             "sections/files; per-voice findings remain)",
    )
    convert.add_argument(
        "--slot",
        dest="slot",
        type=str,
        action="append",
        metavar="N",
        help="only this slot: the DX7II voice slots (1-64) with `voices`, or the "
             "positions in a single-voice dump; the performance slots (1-32) with "
             "`performances`. Repeatable (`--slot 3 --slot 45-50`: one slot or one "
             "range per option). A bank is 32 slots written whole, so `banks` and "
             "`package` refuse it",
    )
    convert.add_argument(
        "--peg-factors",
        type=str,
        default=DEFAULT_PEG_FACTORS,
        metavar="proportional|halving|a,b,c,d",
        help="pitch EG scaling table: proportional (50,25,6.25,3.125, default), "
             "halving (50,32,16,8), or four numbers in 0..50. These are alternatives "
             "for pitch EG scaling, not conversion modes; see docs/tool/peg-tables.md",
    )
    convert.set_defaults(func=cmd_convert)

    _family(sub, "a software target (takes one .syx file)")
    recipe_intro = (
        "Experimental: read the original DX7II dump and print proposed settings for\n"
        "voice A in single, or A and B in dual or split. No files are written and\n"
        "no plug-in is run. Missing voices stop the recipe; missing supplements\n"
        "leave unknown settings in the full sheet and prevent quiet output."
    )
    recipe_cmd = sub.add_parser(
        "recipe",
        help="experimental setup instructions for a DX7II performance in Dexed or OPS7",
        description=recipe_intro,
        epilog=(
            "Choose a target and a performance slot, for example:\n"
            "  dxconvey recipe dexed FILE --slot 3\n"
            "  dxconvey recipe ops7 FILE --slot 3\n\n"
            "Dexed: use the largest depth and enable each active destination.\n"
            "OPS7: keep source depths separate; matrix scaling is unverified.\n"
            "The register describes limits of the selected profile, not every possible\n"
            "host setup. Use `convert` separately to export voices or banks."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    target_kinds = recipe_cmd.add_subparsers(dest="target", metavar="KIND", required=True)
    for name, target in recipe_module.TARGETS.items():
        chosen = target_kinds.add_parser(
            name,
            help=f"the recipe for {target.label}: {target.summary}",
            description=(
                f"{recipe_intro}\n\n{target.label}: {target.summary}.\n"
                f"Profile source: {target.source}."
            ),
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        chosen.add_argument("path", metavar="FILE", help=_ONE_FILE)
        chosen.add_argument(
            "--slot",
            action="append",
            default=None,
            metavar="N",
            help="only this performance slot (1-32), or a range (`--slot 3 --slot 20-25`); "
                 "without it, every programmed performance in the dump",
        )
        chosen.set_defaults(func=cmd_recipe)

    _family(sub, "a search over many dumps (takes a list)")
    search_cmd = sub.add_parser(
        "search",
        help="which voices of a set of dumps answer a query: a tag, a name, the words "
             "of the behaviour",
        description=(
            "Find the voices of one or more dumps that answer a query, and say **where** "
            "each one is: the file, the slot, the name, the tag and the algorithm.  The "
            "criteria are the words the sheets already print — a tag or one of the eight "
            "categories of `--type`, a piece of the name, and the words of the fourteen "
            "behaviour axes of `instrument behaviour`. Repeated --type is OR; "
            "behaviour criteria combine with AND. Matching files with the same name "
            "include enough parent directories to distinguish them. Use the source "
            "path for `show voice FILE --slot N --sheet`. "
            "`-q` prints the rows without the summary line."
        ),
    )
    search_cmd.add_argument(
        "paths", nargs="+", metavar="FILE", help="a .syx file, or a directory of them"
    )
    search_cmd.add_argument(
        "--type",
        dest="sound_type",
        action="append",
        default=None,
        metavar="TYPE",
        help=(
            "only voices whose sound type is TYPE — one of the 17 tags or one of the 8 "
            "coarse words, as `show voice --type` takes them (repeatable, and then any "
            "of them)"
        ),
    )
    search_cmd.add_argument(
        "--name",
        default=None,
        metavar="TEXT",
        help="only voices whose name contains TEXT (case insensitive)",
    )
    search_cmd.add_argument(
        "--sound",
        dest="sounds",
        action="append",
        default=None,
        metavar="WORD",
        help=(
            "only voices that behave in a way the word names (repeatable, and then all "
            "of them) — one of the words of the fourteen axes, which `dxconvey "
            "instrument behaviour` prints: `--sound decaying --sound inharmonic`"
        ),
    )
    search_cmd.set_defaults(func=cmd_search)

    _family(sub, "the reference (help, the generated documents and the tool itself)")
    help_cmd = sub.add_parser(
        "help",
        help="the help of the tool, of one command, or the map of all of them",
        description=(
            "Print the help of the whole command line — the same page as "
            "`dxconvey --help` — the help of one command (the same page as "
            "`dxconvey COMMAND -h`), or the map of all of them: `dxconvey help map` "
            "names the six groups, the verbs and every kind, one line each, so the "
            "shape of the tool can be read in one page — and `--tree` draws that same "
            "map with its branches, without the full path on every line."
        ),
    )
    help_cmd.add_argument(
        "--tree",
        action="store_true",
        help="draw the map with its branches instead of one line per command: the shape "
        "of the tool at a glance, without the full path on every line (only with `help "
        "map`)",
    )
    help_cmd.add_argument(
        "topic",
        nargs="*",
        metavar="COMMAND",
        help="the command whose help to print — `show voice` for the page of a kind, "
             "`map` for the whole shape (default: the whole command line)",
    )
    help_cmd.set_defaults(func=cmd_help)

    about_cmd = sub.add_parser(
        "about",
        help="who wrote this tool, where it lives, and how to support it",
        description=(
            "The tool's own page: the version it is and the day that number was\n"
            "written, what it does in one line, and the state the number carries — on\n"
            "a 0.x line the command line may still change.  Then the author, the page\n"
            "of the project, the repository and the donation link: one row per fact,\n"
            "so the two addresses can be copied.  `--version` prints the number alone,\n"
            "for a script.  The licence is not on this page — the file `LICENSE` says\n"
            "it — and neither is an inbox: the channel of a program is the tracker of\n"
            "its repository."
        ),
    )
    about_cmd.set_defaults(func=cmd_about)

    docs_cmd = sub.add_parser(
        "docs",
        help="print a generated reference document (markdown, to stdout)",
        description=(
            "Print one of the three documents this command generates from the code: "
            "the command line (docs/tool/cli.md), the 32 algorithms "
            "(docs/instrument/dx7-algorithms.md) and the intonations "
            "(docs/instrument/microtuning.md).  Redirect it to the file it "
            "documents to regenerate that file: these three pages are generated and "
            "never edited by hand, and the rest of `docs/` is written by hand and "
            "printed by no verb.  `check` prints no document: it compares the three "
            "files with what their commands print now, and says which of them are "
            "stale.  These are the maintainer's commands: the musician's verbs "
            "print no markdown."
        ),
    )
    documents = docs_cmd.add_subparsers(
        dest="document", metavar="{cli,algorithms,tuning,check}", required=True
    )
    for document_name, document_text, document_page, _path in _DOCUMENTS:
        document = documents.add_parser(
            document_name, help=document_text, description=document_page
        )
        if document_name != "cli":
            document.add_argument(
                "--in",
                dest="source",
                action="append",
                metavar="PATH",
                help=(
                    "a dump (.syx file), or a directory of them, whose statistics "
                    "the document counts; repeat it to name more than one (default: "
                    "the reference dumps the checkout names, if any)"
                ),
            )
        document.set_defaults(func=cmd_docs, document=document_name)
    #: the fourth kind is not a document: it answers whether the three files are
    #: still what their commands print, which is the question the tests used to be
    #: the only place to ask
    checking = documents.add_parser(
        "check",
        help="check the three generated documents against their files (exit 1 if stale)",
        description=(
            "Compare the three files `docs` generates — `docs/tool/cli.md`, "
            "`docs/instrument/dx7-algorithms.md`, `docs/instrument/microtuning.md` "
            "— with what their commands print now: one row each, the path, the "
            "command and `up to date`, `stale` or `not found`, with exit 1 when one "
            "of them is not what its command prints.  A stale file is regenerated "
            "by running the command and redirecting it over the path, and the file "
            "travels in the same change.  The paths are read where this "
            "package lives, and the two instrument documents count the statistics "
            "of the checkout's reference dumps when it names any; a checkout that "
            "names none compares them with the counts left out."
        ),
    )
    checking.set_defaults(func=cmd_docs, document="check")
    return parser


def _slot_range(value: str) -> set[int]:
    """``--slot 3`` or ``--slot 45-50``: one slot, or one range of them.

    One option takes one value: a comma list is not a
    value, it is several values wearing one option's clothes — the reader who wants
    two slots writes the option twice.
    """
    text = value.replace(" ", "")
    if "," in text:
        raise ValueError(
            "--slot accepts one number or one range: "
            f"write {' '.join('--slot ' + part for part in text.split(',') if part)}"
        )
    try:
        if "-" in text.lstrip("-"):
            first, last = map(int, text.split("-", 1))
        else:
            return {int(text)}
    except ValueError:
        raise ValueError(f"not a slot: {value!r}") from None
    if first > last:
        raise ValueError(
            f"--slot {first}-{last} is a reversed range: write --slot {last}-{first}"
        )
    # Keep an invalid endpoint for validation without expanding an unbounded range.
    if first < 1 or last > 64:
        return {first, last}
    return set(range(first, last + 1))


def _peg_factors(value: str | tuple[float, ...]) -> tuple[float, ...]:
    """The pitch EG table, read by the command: a bad one is a sentence, not a usage block."""
    if isinstance(value, tuple):
        return value
    return parse_peg_factors(value)


CONVERT_KINDS = ("banks", "package", "voices", "performances")

#: What each kind of `convert` writes, said once.  Three readers take these
#: sentences — the page of the bare verb, the `-h` of the verb (which is where a
#: kind is discovered) and, through it, the generated `docs/tool/cli.md` — because a
#: kind named in one place and unexplained in another is a kind half introduced.
CONVERT_KIND_LINES = {
    "banks": "one or two 32-voice DX7 banks, loadable by a DX7 or Dexed as a "
    "cartridge: the everyday answer, and what `convert FILE` does",
    "package": "the source and converted banks in one tree: DX7/ with the banks and "
    "their reports, DX7II/ with the source and its own, README.txt, all in a folder "
    "named after the dump",
    "voices": "one DX7 voice file per source voice, named after the voice, with its "
    "supplement when present; two voices of one name and one content share a file; "
    "also a register of the run",
    "performances": "one folder per performance: the voices it plays, and how to play "
    "it on a DX7",
}

#: The three shapes of the command line, and the thing the words alone cannot say:
#: a word can be a kind or a file, and only two of them make a run.
_CONVERT_SHAPES = (
    "the shapes: `convert` alone, the kinds and what each writes; `convert FILE`, "
    "the banks, which is the everyday answer; `convert KIND FILE`, that kind.  One "
    "file at a time."
)

#: The synopsis, written here because argparse renders `nargs="*"` as `[KIND FILE
#: ...]` and the second file is refused: a page that promises a list of dumps and
#: then answers `one file at a time` does not describe the tool.  A test holds it to
#: the options the parser really has.
CONVERT_USAGE = (
    "dxconvey convert [-h] [-o OUT] [--bank-id N] [--function-params MODE]\n"
    "                        [--slot N] [--peg-factors TABLE] [KIND] [FILE]"
)


def _kind_blocks(indent: str = "", width: int = 78) -> list[str]:
    """The four kinds, each sentence hanging under the sentence column."""
    lines: list[str] = []
    for kind, sentence in CONVERT_KIND_LINES.items():
        lines.extend(
            textwrap.wrap(
                sentence,
                width,
                initial_indent=f"{indent}{kind:<14}",
                subsequent_indent=" " * (len(indent) + 14),
            )
        )
    return lines


def _one_of(words: tuple[str, ...]) -> str:
    """The words as a sentence names them: `a, b or c`, never as a list."""
    return ", ".join(words[:-1]) + " or " + words[-1]


def _bank_id(value: int | None, kind: str) -> None:
    """Refuse an ID outside the tool's filename contract or a kind without banks."""
    if value is None:
        return
    if kind not in ("banks", "package"):
        raise ValueError(
            f"--bank-id numbers the banks of `banks` and `package`, not the files of "
            f"`{kind}`"
        )
    validate_bank_id(value)


def _factor_words(factors: tuple[float, ...]) -> list[str]:
    """The four factors as the table prints them: `50`, `25`, `6.25`, `3.125`."""
    return [f"{factor:g}" for factor in factors]


def _convert_page(quiet: bool = False) -> str:
    """What the verb answers with no file: the shapes a conversion takes.

    ``quiet`` is the outermost depth, and it drops what the page says around the
    kinds: the heading, the paragraph on what the move costs and the line that points
    at the options — the way the record kinds of `show` print their records without
    the file's identity and the heading.  What is left is the four kinds and
    the sentence of each, from the one declaration the pages and the help share.
    """
    if quiet:
        return "\n".join(_kind_blocks())
    return "\n".join(
        [
            "CONVERT  carry a DX7II dump to a DX7, and say what the move costs",
            "",
            *_kind_blocks(),
            "",
            "the move      the voice data a DX7 shares goes as it is; the AMS is remapped",
            "              and the pitch EG rescaled, so some settings arrive changed or",
            "              not at all — the register of what was lost is written with them",
            "more          `convert -h` for the options (`--slot`, `--function-params`,",
            "              `--peg-factors`, `--bank-id`), and",
            "              docs/tool/convert-requirements.md for the contract",
        ]
    )


def _convert_target(args: argparse.Namespace) -> tuple[str, str] | None:
    """The kind and the file of this command line, or None for the bare verb.

    The shapes are ``convert FILE`` — the cartridge, the musician's first
    command — and ``convert KIND FILE``.  Everything else is a mistake, and it is
    named as one: the kind that is not a kind, the kind that has no file.
    """
    words = list(args.words)
    if not words:
        if args.out is not None:
            raise ValueError(
                "convert needs a file: `dxconvey convert FILE -o OUT`, or "
                "`dxconvey convert banks FILE -o OUT`"
            )
        return None
    if len(words) == 1:
        if words[0] in CONVERT_KINDS:
            raise ValueError(
                f"the kind '{words[0]}' needs a file: "
                f"`dxconvey convert {words[0]} FILE -o OUT`"
            )
        return "banks", words[0]
    if len(words) == 2:
        if words[0] not in CONVERT_KINDS:
            raise ValueError(
                f"{_diagnostic_token(words[0])} "
                f"is not a kind of conversion: {_one_of(CONVERT_KINDS)}"
            )
        return words[0], words[1]
    given = " ".join(_diagnostic_token(word, "  ", quoted=False) for word in words[1:])
    first = _diagnostic_token(words[0], "  ")
    raise ValueError(f"one file at a time: 'convert' was given {given} after {first}")


def _slot_words(numbers: list[int]) -> str:
    """`3, 45-47`: a run of three or more as the range the reader typed."""
    words: list[str] = []
    start = previous = None
    for number in numbers:
        if start is None:
            start = previous = number
            continue
        if number == previous + 1:
            previous = number
            continue
        words.append(f"{start}-{previous}" if previous - start >= 2 else _plain(start, previous))
        start = previous = number
    if start is not None:
        words.append(f"{start}-{previous}" if previous - start >= 2 else _plain(start, previous))
    return ", ".join(words)


def _plain(first: int, last: int) -> str:
    return f"{first}" if first == last else f"{first}, {last}"


def _picked_words(bundle: Bundle, kind: str, chosen: list[set[int]] | None) -> str:
    """`slots 3, 45-47` — the slots the report has to admit to.

    The word is the file's: a voice dump has no slot number, so the numbers of
    `--slot` read there are positions in the file, and the header of the run says
    `position 1` — which is what the register beside it already said.
    """
    words = []
    if chosen:
        numbers = sorted({number for text in chosen for number in _slot_range(text)})
        word = (
            "slot" if kind == "performances" or bundle.voice_banks else "position"
        )
        words.append(
            (f"{word} " if len(numbers) == 1 else f"{word}s ") + _slot_words(numbers)
        )
    return " · ".join(words)


def _chosen_slots(chosen: list[str] | None, kind: str) -> set[int] | None:
    """The slots the command named, merged, and checked against this kind's numbering.

    A number outside the instrument is a mistake in the command line (exit 2) and
    is said with the range it should be in; a number inside it but absent from the
    file is a report (exit 1), and the converter says it holds fewer.  The value is
    read here and not by argparse, so a mistake is one sentence and not a usage
    block (the same refusal applies across verbs).
    """
    if not chosen:
        return None
    slots: set[int] = set()
    for text in chosen:
        slots |= _slot_range(text)
    # Whole-bank exports suggest the same selection for `convert voices`.
    limit = 32 if kind == "performances" else 64
    noun = "performance" if kind == "performances" else "voice"
    for number in sorted(slots):
        if not 1 <= number <= limit:
            raise ValueError(f"--slot {number} is outside the {noun} range 1-{limit}")
    return slots


def _fill(sentence: str, width: int = REPORT_WIDTH, indent: str = "  ") -> str:
    """Prose wrapped to the width, and never inside a command.

    A wrapped refusal keeps the columns of the page it is read with, but a
    command broken across two lines cannot be copied, and these sentences exist to be
    copied: they name the kind that takes the option and write the command to use
    instead.  So the `backticked` spans are held out of the wrapping and put back
    whole afterwards.
    """
    spans = re.findall(r"`[^`]*`", sentence)
    held = sentence
    # a placeholder of the **same length** as the span: a short one would let the
    # wrapper believe the line fits, and the restored command would pass the width.
    # Each placeholder carries its own index, because two spans of the same length
    # (`` `show sysex` `` and `` `show counts` ``) would otherwise be one string, and
    # the restore would put the first of them in both places
    placeholders = [_placeholder(index, len(span)) for index, span in enumerate(spans)]
    for span, filler in zip(spans, placeholders):
        held = held.replace(span, filler, 1)
    filled = "\n".join(
        textwrap.fill(
            line,
            width,
            subsequent_indent=indent,
            break_on_hyphens=False,
            break_long_words=False,  # a command longer than the line goes on its own
        )
        for line in held.splitlines()
    )
    for span, filler in zip(spans, placeholders):
        filled = filled.replace(filler, span)
    return filled


def _placeholder(index: int, length: int) -> str:
    """A filler of one span's own length that no other span can share.

    The body comes from the private use area, so it is one column wide, it is never
    in a sentence of the tool, and it is different for every index.
    """
    return "\x00" + chr(0xE000 + index) * (length - 2) + "\x00"


def _refuse(sentence: str) -> None:
    """What the tool says when it refuses: one sentence, on stderr, inside the width.

    Every verb that says no says it here, because a refusal names the thing that is
    wrong and, for a mistake in the command line, the command that would work instead —
    and a line the terminal breaks where it likes lands in the middle of that
    command.  `_fill` holds the `commands` out of the wrap; the rest is prose at
    `REPORT_WIDTH`.
    """
    print(_fill(f"dxconvey: {sentence}"), file=sys.stderr)


def _refuse_output_conflict(problem: OutputConflictError) -> None:
    """Split long paths into lossless directory/file fields, not truncated prose."""
    message = _fill(f"dxconvey: {problem}")
    if (len(str(problem.path)) + 2 <= REPORT_WIDTH
            and max(map(len, message.splitlines()), default=0) <= REPORT_WIDTH):
        print(message, file=sys.stderr)
        return
    lines = ["dxconvey: refusing to overwrite"]
    for label, value in (("directory", str(problem.path.parent)), ("file", problem.path.name)):
        prefix = f"  {label}: "
        width = REPORT_WIDTH - len(prefix)
        # Slice rather than prose-wrap: repeated spaces and hyphens are path data.
        for offset in range(0, len(value), width):
            lines.append((prefix if offset == 0 else " " * len(prefix)) + value[offset:offset + width])
    lines.append("  name another directory with -o OUT")
    print("\n".join(lines), file=sys.stderr)


def cmd_convert(args: argparse.Namespace) -> int:
    try:
        target = _convert_target(args)
    except ValueError as problem:
        _refuse(f"{problem}")
        return 2
    if target is None:
        print(_convert_page(args.quiet))
        return 0
    kind, path = target
    selected_voices = None
    try:
        if not Path(path).is_file():
            shown = _diagnostic_token(str(path), "  ", quoted=False)
            raise ValueError(f"not a file: {shown}")
        # beside the dump, in a folder named after it: the verb works with no
        # option, and the name says what it holds
        out = args.out if args.out is not None else Path(path).parent / f"{Path(path).stem}-dx7"
        # a destination that is a file is a mistake in the command line, and it is
        # said before anything about the file is read: exit 2 comes before exit 1
        if out.exists() and not out.is_dir():
            raise ValueError(f"-o names a file, not a directory: {out}")
        _bank_id(args.bank_id, kind)
        factors = _peg_factors(args.peg_factors)
        if args.function_params not in FUNCTION_PARAM_MODES:
            names = _one_of(FUNCTION_PARAM_MODES)
            raise ValueError(f"--function-params is one of {names}, not {args.function_params}")
        try:
            bundle = Bundle.from_file(path)
        except IndexError as problem:
            # a message that ends before its payload is a file that was read and is
            # malformed: exit 1, with the sentence of the file and not of the command
            raise SourceError("source has a truncated SysEx message") from problem
        slots = _chosen_slots(args.slot, kind)
        if kind in ("banks", "package"):
            if slots:
                _refuse(f"--slot is not supported by 'convert {kind}': a DX7 bank contains 32 voices")
                line = "  use: dxconvey convert voices FILE"
                for value in args.slot:
                    # Keep each validated range and its option together when wrapping.
                    bounds = value.replace(" ", "").split("-")
                    option = " --slot " + "-".join(str(int(n)) for n in bounds)
                    if len(line) + len(option) > REPORT_WIDTH:
                        print(line, file=sys.stderr)
                        line = "      "
                    line += option
                print(line, file=sys.stderr)
                return 2
            writer = convert_package if kind == "package" else convert_banks
            paths = writer(
                bundle, out, factors, args.function_params, bank_id=args.bank_id
            )
        elif kind == "voices":
            selected_voices = voice_selection(bundle, slots)
            paths = convert_voices(
                bundle, out, factors, slots=slots,
                function_params=args.function_params,
            )
        else:
            # one folder per performance: the folders are the performances asked for,
            # so there is no second number for the report to carry
            paths = convert_performances(
                bundle, out, factors, slots=slots,
                function_params=args.function_params,
            )
    except OutputConflictError as problem:
        _refuse_output_conflict(problem)
        return 2
    except SourceError as problem:
        # the file was read and the answer is "none": exit 1, not 2
        if isinstance(problem, UnmatchedSupplements):
            _refuse(problem.summary)
            print(f"  {problem.reason}", file=sys.stderr)
            print("  conversion stopped: no files written", file=sys.stderr)
            return 1
        if isinstance(problem, InvalidVoiceData):
            _refuse(f"{Path(path).name} is malformed: {problem}")
            return 1
        _refuse(f"{problem}")
        if isinstance(problem, SupplementWithoutVoice):
            if problem.count == 1:
                print("  the supplement alone cannot be converted into a DX7 voice", file=sys.stderr)
            else:
                print("  supplements alone cannot be converted into DX7 voices", file=sys.stderr)
        elif isinstance(problem, VoiceDumpWithoutBank):
            print("  use: dxconvey convert voices FILE", file=sys.stderr)
        return 1
    except (OSError, ValueError) as problem:
        _refuse(f"{problem}")
        return 2
    if args.quiet:
        for path in paths:
            print(path)
        return 0
    print(
        convert_report(
            Path(path),
            out,
            kind,
            bundle,
            paths,
            peg=f"{peg_table(factors)} · {', '.join(_factor_words(factors))}",
            picked=_picked_words(bundle, kind, args.slot),
            selected_voices=selected_voices,
        )
    )
    return 0


def _named_by(voice, number: int | None) -> bool:
    """True when a ``--slot`` number names this voice.

    In a bank the numbers are the DX7II slots (1..64).  A single voice dump has
    no slot number — the file says what the voice *is*, not where it lives — and
    there the number is the position in the file (docs/instrument/sysex-files.md §4).  Both
    readings make `--slot 1` mean "the first voice of this file".
    """
    if number is None:
        return False
    if voice.standalone:
        return voice.position == number
    return voice.global_slot == number


def cmd_show_voice(args: argparse.Namespace) -> int:
    """The one-line rows of the voices of one dump, or their sheets."""
    sheet = args.sheet or args.plots
    if args.quiet and (sheet or args.describe):
        # one sentence, always the same: the list of what a row cannot be
        _refuse("-q prints one line per voice: it takes no --sheet, "
            "--describe or --plots")
        return 2
    if args.all and (args.slot or args.name or args.sound_type):
        _refuse("--all widens the list: with a filter (--slot, --name, "
            "--type) it already names the voices it wants")
        return 2
    # the number is checked here and not against the file: a DX7II has 64 voice
    # slots, so 65 is a mistake in the command line (exit 2), not a filter that
    # matched nothing (exit 1).  A dump that holds fewer voices is a different
    # thing: there the filter is right and the file has nothing to give.
    for number in args.slot or ():
        if not 1 <= number <= 64:
            _refuse(f"the voice slot is 1-64, not {number}")
            return 2
    if args.sound_type:
        # a word is a tag or one of the coarser words of the catalogue, and the tags
        # are what the filter compares: `taxonomy.tags_of` is the one place that knows
        # the difference, so the CLI cannot hold a second copy of the fold
        words = {word.strip().lower() for word in args.sound_type}
        unknown = sorted(word for word in words if not taxonomy.tags_of(word))
        if unknown:
            _refuse(
                "unknown sound type " + ", ".join(repr(word) for word in unknown)
                + "\n  `dxconvey instrument sound-type` lists the sound types and families accepted by --type"
            )
            return 2
        args.sound_type = frozenset().union(*(taxonomy.tags_of(word) for word in words))
    if args.describe and args.plots:
        _refuse("--describe says what it sounds like instead of drawing the "
            "sheet: it takes no --plots")
        return 2
    bundle = _one(args.paths[0])
    if bundle is None:
        return 2
    refused = _refuse_unread(bundle)
    if refused is not None:
        return refused

    if args.portability and not bundle.ok:
        _refuse("cannot assess portability: " + "; ".join(bundle.problems))
        return 1
    wanted = set(args.slot or ())
    chosen = []
    for voice in bundle.voices:
        # Both filters, when both are given: `--slot 3 --name Bass` is the voice
        # in slot 3 *and* named Bass, the way `show performance` reads them.
        if wanted and not any(_named_by(voice, number) for number in wanted):
            continue
        if args.name and args.name.lower() not in voice.name.lower():
            continue
        if args.sound_type:
            # the row prints the tag the sheet prints, so the filter reads the same
            # model and not a second classifier that would drift from it
            guess = taxonomy.imitate(
                voice,
                algorithms.by_number(voice.algorithm + 1),
                voice.name,
                supplement=bundle.supplement_for(voice),
            )
            if guess.tag not in args.sound_type:
                continue
        if not wanted and not args.name and not args.sound_type:
            if voice.is_init and not voice.standalone and not args.all:
                # A factory INIT slot is an empty slot in a bank; in a single voice
                # dump the voice *is* the file, and leaving the only voice out would
                # make the report say "no voice matches" about the file's subject.
                continue
        chosen.append(voice)
    found = len(chosen)
    if len(chosen) > 1 and not args.quiet and not wanted and not args.name and not args.portability:
        # the header is the glance of the whole list: a filter already says what
        # was asked, and a header of one voice would only repeat the row
        print(report.voice_list_header(bundle, chosen))
    if chosen and not sheet and not args.describe and not args.quiet and not args.portability:
        if len(chosen) > 1 and not wanted and not args.name:
            print()
        print(report.voice_table_heading(bundle, chosen))
    for index, voice in enumerate(chosen, 1):
        if args.portability:
            try:
                rendered = render_voice_portability(bundle, voice, quiet=args.quiet)
            except ValueError as problem:
                _refuse(f"cannot assess portability: {problem}")
                return 1
            if index > 1 and not args.quiet:
                print()
            print(rendered)
        elif args.describe:
            if index > 1:
                print()
            print(describe_voice(bundle, voice))
        elif not sheet:
            print("\n".join(report.voice_brief_line(
                bundle, voice, table=not args.quiet
            )))
        else:
            if index > 1:
                print()
            print(
                render_voice(
                    bundle,
                    voice,
                    timing=True,
                    plots=args.plots,
                    glyphs=glyphs.GLYPHS[args.glyphs],
                )
            )
    if found and not sheet and not args.describe and not args.quiet and not args.portability:
        if report.carries_supplements(bundle) and any(
            bundle.supplement_for(voice) is None for voice in chosen
        ):
            print("\n? = this file has no supplement for the voice.")
    if not found:
        _refuse("no voice matches"
            + (f" --name {args.name!r}" if args.name else "")
            + (
                " --type " + ", ".join(sorted(args.sound_type))
                if args.sound_type
                else ""
            )
            + (
                " --slot " + ", ".join(str(number) for number in sorted(wanted))
                if wanted
                else ""
            ))
        return 1
    return 0


def _four(spec: str, label: str) -> tuple[int, ...]:
    try:
        numbers = tuple(int(chunk) for chunk in spec.replace(" ", "").split(","))
    except ValueError:
        numbers = ()
    if len(numbers) == 1 and label == "rates":  # one rate for the four segments
        numbers *= 4
    if len(numbers) != 4 or not all(0 <= n <= 99 for n in numbers):
        raise ValueError(f"{label} are four numbers 0-99 separated by commas, not {spec!r}")
    return numbers


def _voice_and_operator(args: argparse.Namespace) -> tuple:
    """The voice and the operator ``--in``/``--slot``/``--name``/``--op`` point at."""
    if args.op is None or (args.slot is None and not args.name):
        raise ValueError("--in needs the voice (--slot or --name) and the operator (--op)")
    if not 1 <= args.op <= 6:
        raise ValueError(f"no operator {args.op}, the operators are 1..6")
    if len(args.source) > 1:
        # `--in` repeats for the kinds that count a list of dumps; this one measures
        # one operator of one voice, and a second dump used to be dropped in silence
        raise ValueError(
            f"--in takes one dump, not {len(args.source)}: an envelope is measured "
            "on one operator of one voice"
        )
    bundle = _one(args.source[0])
    if bundle is None:
        raise ValueError("cannot read the dump")
    found = [
        voice
        for voice in bundle.voices
        if _named_by(voice, args.slot)
        or (args.name and args.name.lower() in voice.name.lower())
    ]
    if len(found) != 1:
        raise ValueError(
            f"{len(found)} voices match, --slot/--name must pick exactly one"
            + ("".join(f"\n  {v.slot_label:>3s} {v.name}" for v in found[:10]))
        )
    voice = found[0]
    return voice, next(op for op in voice.operators if op["operator"] == args.op)


def _operator_of(args: argparse.Namespace) -> dict:
    """The operator ``--in`` / ``--slot`` / ``--name`` / ``--op`` point at, or ``ValueError``."""
    return _voice_and_operator(args)[1]


def _differences(runs: list) -> list[str]:
    """What tells the curves apart: ``L4=60`` for the numbers that are not the same."""
    names = [f"R{i}" for i in range(1, 5)] + [f"L{i}" for i in range(1, 5)]
    values = [r.rates + r.levels for r in runs]
    varying = [i for i in range(8) if len({v[i] for v in values}) > 1]
    labels = []
    for v in values:
        parts: list[str] = []  # L2 and L3 with one value say ``L2=L3=85``
        for i in varying:
            if parts and parts[-1].endswith(f"={v[i]}") and i - 1 in varying and v[i - 1] == v[i] and names[i][0] == names[i - 1][0]:
                parts[-1] = parts[-1].split("=")[0] + f"={names[i]}={v[i]}"
            else:
                parts.append(f"{names[i]}={v[i]}")
        labels.append(" ".join(parts))
    return labels


def cmd_envelope(args: argparse.Namespace) -> int:
    header = None
    label = None
    try:
        for option, value in (
            ("--sustain", args.sustain),
            ("--hold", args.hold),
            ("--window", args.window),
        ):
            if value is not None and not math.isfinite(value):
                raise ValueError(f"{option} needs a finite number, not {value}")
        output_level, scaling = args.output_level, args.rate_scaling
        velocity, kvs = args.velocity, args.kvs
        if args.source and (args.rates or args.levels):
            raise ValueError(
                "the numbers come from --rates and --levels, or from --in, "
                "never from both"
            )
        if args.source:
            voice, op = _voice_and_operator(args)
            # the answer says what it is an answer about: the operator, and whose
            header = f"OP{op['operator']} of '{voice.name}'"
            label = header
            sets = [(tuple(op[f"eg_rate_{i}"] for i in range(1, 5)), tuple(op[f"eg_level_{i}"] for i in range(1, 5)))]
            output_level = op["output_level"] if output_level is None else output_level
            scaling = op["osc_rate_scaling"] if scaling is None else scaling
            if velocity is not None and kvs is None:
                kvs = op["key_vel_sensitivity"]
        elif args.rates and args.levels:
            rates = [_four(r, "rates") for r in args.rates]
            levels = [_four(l, "levels") for l in args.levels]
            count = max(len(rates), len(levels))
            if len(rates) not in (1, count) or len(levels) not in (1, count):
                raise ValueError("--rates and --levels: one of each, or the same number of both")
            sets = [(rates[i % len(rates)], levels[i % len(levels)]) for i in range(count)]
        elif args.rates or args.levels:
            raise ValueError("give both --rates and --levels, or neither")
        else:
            # the verb answers with no numbers at all: the init voice, OP1
            init = dx7.decode_voice(dx7.INIT_VOICE)
            op = next(o for o in init.operators if o["operator"] == 1)
            sets = [
                (
                    tuple(op[f"eg_rate_{i}"] for i in range(1, 5)),
                    tuple(op[f"eg_level_{i}"] for i in range(1, 5)),
                )
            ]
            output_level = op["output_level"] if output_level is None else output_level
            scaling = op["osc_rate_scaling"] if scaling is None else scaling
            label = "the init voice, OP1"
            header = f"{label} · the DX7 ships with this envelope"

        if args.op is not None and not args.source:
            raise ValueError("--op selects an operator of a dump: it needs --in")
        if not args.plot and any(
            value is not None
            for value in (args.axis, args.width, args.height, args.window)
        ):
            raise ValueError(
                "--axis, --width, --height and --window shape the figure: they need "
                "--plot"
            )
        if args.window is not None and args.window <= 0:
            raise ValueError(
                f"the window is a positive time, not {args.window:g} s"
            )
        if args.no_table and not args.plot:
            raise ValueError("--no-table prints the figure only: it needs --plot")
        axis = args.axis or "db"
        width = args.width if args.width is not None else 80
        height = args.height if args.height is not None else 16
        sustain = 2.0 if args.sustain is None else args.sustain
        if sustain < 0:
            raise ValueError("the key stays down a time: --sustain is not negative")
        if args.hold is not None and args.hold < 0:
            raise ValueError("the key goes up after a time: --hold is not negative")
        output_level = 99 if output_level is None else output_level
        scaling = 0 if scaling is None else scaling
        if not (0 <= output_level <= 99 and 0 <= scaling <= 7 and 0 <= args.note <= 127):
            raise ValueError("output level is 0-99, rate scaling 0-7, note 0-127")
        if velocity is None and kvs is not None:
            raise ValueError("--kvs sets the sensitivity of --velocity: give both")
        if velocity is not None and not 0 <= velocity <= 127:
            raise ValueError(f"the velocity is 0-127, not {velocity}")
        if kvs is not None and not 0 <= kvs <= 7:
            raise ValueError(f"the key velocity sensitivity is 0-7, not {kvs}")
        if velocity is not None and kvs is None:
            if args.source:
                kvs = 0
            else:
                raise ValueError("with --rates and --levels, --velocity needs --kvs (no operator to take it from)")
        if args.plot and (width < 20 or height < 5):
            raise ValueError("the plot needs at least --width 20 and --height 5")

        def run_all(hold):
            return [
                envelope.trace(r, l, output_level=output_level, rate_scaling=scaling,
                               note=args.note, sustain=sustain, hold=hold,
                               velocity=velocity, velocity_sensitivity=kvs or 0)
                for r, l in sets
            ]

        runs = run_all(args.hold)
        if len(runs) > 1 and args.hold is None:  # one key up for all the curves
            runs = run_all(max(r.key_up for r in runs))
    except ValueError as problem:
        _refuse(f"{problem}")
        return 2
    names = _differences(runs) if len(runs) > 1 else None
    _machine(args, "envelope")
    if args.quiet:
        # one row per envelope: the five segments read as one sentence
        for index, run in enumerate(runs):
            label = " · ".join(part for part in (
                label, names[index] if names else ""
            ) if part)
            print(f"{label} · {envelope.summary(run)}" if label else envelope.summary(run))
        return 0
    if header:
        print(header)
        print()
    if args.plot:
        print(envelope.render_plot(runs, axis=axis, width=width, height=height, labels=names,
                                  glyphs=glyphs.GLYPHS[args.glyphs], span=args.window))
    if not (args.plot and args.no_table):
        for index, run in enumerate(runs):
            if args.plot or index:
                print()
            if names:
                print(names[index])
            print(envelope.timing_table(run))
        # the footnote of the table: where the seconds come from — the chip's model,
        # not a stopwatch.  A figure alone (`--plot --no-table`) has no numbers
        # to explain, and the documents carry the drawing and not the table.
        print()
        for line in envelope.MODEL_NOTE:
            print("  " + line)
    return 0


def cmd_scaling(args: argparse.Namespace) -> int:
    """The keyboard level scaling of one operator: the map, or one key of it."""
    try:
        hand = (
            args.break_point,
            args.left_depth,
            args.right_depth,
            args.left_curve,
            args.right_curve,
            args.curves,
        )
        if args.source and any(value is not None for value in hand):
            raise ValueError(
                "the numbers come from the flags, or from --in, never from both"
            )
        if args.curves and any(
            value is not None
            for value in (
                args.break_point,
                args.left_depth,
                args.right_depth,
                args.left_curve,
                args.right_curve,
            )
        ):
            raise ValueError(
                "--curves draws the four shapes: it takes no break point and no "
                "left or right curve or depth, which describe one operator"
            )
        if args.octaves is not None and not args.slope:
            raise ValueError("--octaves reads the slope: it needs --slope")
        if args.note is not None and not 0 <= args.note <= 127:
            raise ValueError(f"the note is 0-127, not {args.note}")
        if not (0 <= (args.output_level if args.output_level is not None else 99) <= 99):
            raise ValueError(f"the output level is 0-99, not {args.output_level}")
        if args.plot and (args.width if args.width is not None else 80) < 20:
            raise ValueError("the plot needs at least --width 20")
        if not args.plot and (args.axis or args.width or args.height or args.slope):
            raise ValueError(
                "--axis, --width, --height and --slope shape the figure: they need --plot"
            )
        if args.no_table and not args.plot:
            raise ValueError("--no-table prints the figure only: it needs --plot")

        output_level = args.output_level
        header = None
        if args.source:
            voice, op = _voice_and_operator(args)
            fields = scaling.Scaling.from_operator(op)
            output_level = op["output_level"] if output_level is None else output_level
            header = f"OP{args.op} of '{voice.name}' · {fields.label()}"
            if fields.over:
                print(
                    f"note  the depth of this operator is {max(fields.left_depth, fields.right_depth)},"
                    " outside the 0-99 of the panel: the model reads it as 99"
                )
            runs = [scaling.Run.of(fields)]
        else:
            numbers: list[int] = []
            for spec in args.curves or []:
                for name in spec.split(","):
                    if name.strip().lower() in ("all", "*"):
                        numbers.extend(range(4))
                    else:
                        numbers.append(scaling.curve_of(name))
            numbers = list(dict.fromkeys(numbers))
            for name, value in (
                ("break point", args.break_point),
                ("left depth", args.left_depth),
                ("right depth", args.right_depth),
            ):
                if value is not None and not 0 <= value <= 99:
                    raise ValueError(f"the {name} is 0-99, not {value}")
            if args.slope:
                fields = scaling.Scaling.of_curve(numbers[0] if numbers else 0, 0)
                runs = scaling.slope_runs(numbers or list(range(4)), args.octaves or 1)
            elif numbers:
                # the four shapes at the depth where a scaling is visible at all:
                # `--curves` compares the curves, not the depths, which are what
                # `--left-depth` and `--right-depth` say
                deep = scaling.MAX_DEPTH
                fields = scaling.Scaling.of_curve(numbers[0], deep)
                runs = [
                    scaling.Run.of(
                        scaling.Scaling.of_curve(number, deep),
                        label=f"{scaling.CURVES[number]} {deep}",
                    )
                    for number in numbers
                ]
            elif not any(
                value is not None
                for value in (
                    args.break_point,
                    args.left_depth,
                    args.right_depth,
                    args.left_curve,
                    args.right_curve,
                )
            ):
                # the verb answers with no numbers at all: the init voice, OP1
                init = dx7.decode_voice(dx7.INIT_VOICE)
                op = next(o for o in init.operators if o["operator"] == 1)
                fields = scaling.Scaling.from_operator(op)
                output_level = (
                    op["output_level"] if output_level is None else output_level
                )
                header = "the init voice, OP1 · no scaling on the keyboard"
                runs = [scaling.Run.of(fields)]
            else:
                fields = scaling.Scaling(
                    break_point=(
                        args.break_point
                        if args.break_point is not None
                        else scaling.INIT_BREAK_POINT
                    ),
                    left_depth=args.left_depth or 0,
                    right_depth=args.right_depth or 0,
                    left_curve=scaling.curve_of(args.left_curve) if args.left_curve else 0,
                    right_curve=scaling.curve_of(args.right_curve) if args.right_curve else 0,
                )
                if fields.silent:
                    raise ValueError(
                        "give a depth (--left-depth, --right-depth, --curves), or a "
                        "voice with --in"
                    )
                runs = [scaling.Run.of(fields)]
        if not 0 <= fields.break_point <= 99:
            raise ValueError(f"the break point is 0-99, not {fields.break_point}")
        output_level = 99 if output_level is None else output_level
    except ValueError as problem:
        _refuse(f"{problem}")
        return 2

    _machine(args, "scaling")
    if args.quiet:
        # one row per map: the table of eight octaves read as one sentence
        for run in runs:
            # the four fields of the scaling, not the label of one side: a hand-made
            # map has a curve and a depth for each side of the break point — and with
            # `--curves` the runs are the four curves, so each says its own
            label = header if header else (run.label if len(runs) > 1 else fields.label())
            print(f"{label} · {scaling.summary(run, output_level)}")
        return 0
    if header:
        print(header)
    if args.note is not None:
        for run in runs:
            offset = run.at(args.note)
            level = max(scaling.LEVEL_MIN, min(scaling.LEVEL_MAX, output_level + offset))
            where = f" · {run.label}" if len(runs) > 1 else ""
            print(
                f"{scaling.key_name(args.note)} (MIDI {args.note}){where}: "
                f"{offset:+d} level steps ({scaling.value(offset, 'db'):+.1f} dB), "
                f"level {level} of 99"
            )
        return 0
    if args.plot and not args.slope and all(run.flat for run in runs):
        # the same rule as a flat pan EG or a silent LFO: what does nothing is
        # stated, not drawn — five rows of a dashed line with one number on the
        # axis said nothing the line above had not said
        print(
            "no figure: every key plays the same level "
            f"({scaling.value(runs[0].lowest, args.axis or 'db'):+.1f} dB), "
            "so there is no curve to draw"
        )
        return 0
    if args.plot:
        print(
            scaling.render_plot(
                runs,
                break_point=None if args.slope else fields.note,
                axis=args.axis or "db",
                width=args.width if args.width is not None else 80,
                height=args.height if args.height is not None else 13,
                x="depth" if args.slope else "keys",
                glyphs=glyphs.GLYPHS[args.glyphs],
            )
        )
    if args.slope:
        return 0
    if not (args.plot and args.no_table):
        if all(run.flat for run in runs):
            # eight rows of the same number are not a map: what does nothing is
            # stated, as the figure of it already is
            print(f"  no scaling: {scaling.summary(runs[0], output_level)}")
            return 0
        for index, run in enumerate(runs):
            if args.plot or index:
                print()
            if len(runs) > 1 and not header:
                print(run.label)
            print(
                scaling.table(
                    [run], break_point=fields.break_point, output_level=output_level
                )
            )
    return 0


#: what each of the six waveforms does, in the order of the voice byte
LFO_WAVEFORM_GLOSS = (
    "rises over the first half cycle and falls over the second",
    "falls, starting from the middle of the cycle",
    "rises, starting from the middle of the cycle",
    "high for the first half cycle, low for the second",
    "the DX7's own sine, centred on the rest position",
    "a new value at every cycle: the model's own generator",
)


def _lfo_speed_table(columns: int = 2) -> list[str]:
    """speed -> frequency -> period, ``columns`` of them to a row."""
    rows = ["  ".join(f"{'speed':>6}  {'Hz':>7}  {'period':>8}" for _ in range(columns))]
    for start in range(0, 100, columns):
        cells = []
        for speed in range(start, min(start + columns, 100)):
            cells.append(
                f"{speed:>6}  {lfo.frequency(speed):>7.4g}  "
                f"{lfo.time_label(lfo.period(speed)):>8}"
            )
        rows.append("  ".join(cells))
    return rows


def _lfo_delay_table(columns: int = 2) -> list[str]:
    """delay -> hold -> ramp -> total, ``columns`` of them to a row."""
    head = f"{'delay':>5}  {'hold':>8}  {'ramp':>8}  {'total':>8}"
    rows = ["  ".join(head for _ in range(columns))]
    for start in range(0, 100, columns):
        cells = []
        for delay in range(start, min(start + columns, 100)):
            hold, ramp = lfo.delay_times(delay)
            cells.append(
                f"{delay:>5}  {lfo.time_label(hold):>8}  "
                f"{lfo.time_label(ramp):>8}  {lfo.time_label(hold + ramp):>8}"
            )
        rows.append("  ".join(cells))
    return rows


def _worst_speed_difference() -> tuple[int, float]:
    """Where the two frequency tables differ most: the speed, and the difference in %."""
    worst = max(
        lfo.SPEEDS,
        key=lambda speed: abs(lfo.DEXED_FREQUENCIES[speed] / lfo.FREQUENCIES[speed] - 1),
    )
    return worst, abs(lfo.DEXED_FREQUENCIES[worst] / lfo.FREQUENCIES[worst] - 1) * 100


def _indented(rows: list[str], indent: str = "           ") -> list[str]:
    """A table, under the word that introduces it."""
    return [indent + row for row in rows]


def _lfo_identity() -> list[str]:
    """The six waveforms, the two depths, the key sync and the single/multi mode."""
    lines = [
        "LFO  the six waveforms, the two depths, the key sync and the mode",
        "",
        "waveforms  three bits of the voice pick one of six, in this order:",
    ]
    for number, (name, gloss) in enumerate(zip(lfo.WAVEFORMS, LFO_WAVEFORM_GLOSS)):
        lines.append(f"  {number}  {name:<12} {gloss}")
    return lines + [
        "",
        "depths     PMD 0-99 × pitch modulation sensitivity 0-7 · the vibrato, on",
        "           all six operators at once; AMD 0-99 × AMS 0-7 per operator ·",
        "           the tremolo. Both are only as strong as that sensitivity, and 0",
        "           there is silence (docs/instrument/operators.md §6.4)",
        "key sync   one bit of the voice (byte 116): on, the LFO starts from the",
        "           same point of its cycle at every key down; off, it runs free",
        "mode       [DX7II only] one bit of the supplement: single, one LFO for every",
        "           voice, as on a DX7; multi, one LFO per voice",
    ]


def _lfo_speed_block() -> list[str]:
    """The speed in hertz and the two tables behind it."""
    worst, difference = _worst_speed_difference()
    return [
        "speed      a speed 0-99 is a frequency, and the two models agree on it:",
        "           this table is hexter's, which interpolates Jamie Bullock's",
        "           measurements of a real DX7",
        *_indented(_lfo_speed_table()),
        f"           Dexed's own table is at most {difference:.1f} % above this one "
        f"(at speed",
        f"           {worst}), and Dexed's phase arithmetic multiplies its table by "
        "1.0334",
        "           once more when it plays it: an emulator runs the LFO about 3 % fast",
    ]


def _lfo_delay_block() -> list[str]:
    """The delay as the model holds it and ramps it in."""
    return [
        "delay      the modulation holds at zero and then comes in over a ramp;",
        "           a delay of 0 short circuits both phases",
        *_indented(_lfo_delay_table()),
        "           the seconds are the model's arithmetic (Dexed's counter), not",
        "           Yamaha's: docs/instrument/lfo.md §4 keeps the point open",
    ]


def _delays_of(spec: str) -> list[int]:
    """The delays a ``--ramps`` list names, 0-99, in the order they were given."""
    delays: list[int] = []
    for chunk in spec.replace(" ", "").split(","):
        if not chunk:
            continue
        try:
            delay = int(chunk)
        except ValueError:
            shown = _diagnostic_token(chunk, "  ")
            raise ValueError(f"--ramps takes delays 0-99, not {shown}") from None
        if not 0 <= delay <= 99:
            raise ValueError(f"the LFO delay is 0-99, not {delay}")
        delays.append(delay)
    return list(dict.fromkeys(delays))


def _lfo_figure(
    args: argparse.Namespace,
    curves: list,
    word: str,
    low: float,
    high: float,
    *,
    y_ticks: list[float] | None = None,
    ticks: list[tuple[float, str]] | None = None,
) -> None:
    """Print one figure, with the width and the height the command was given."""
    print(
        lfo.render(
            curves,
            y_low=low,
            y_high=high,
            y_word=word,
            y_ticks=y_ticks,
            x_ticks=ticks,
            width=args.width if args.width is not None else 72,
            height=args.height if args.height is not None else 11,
            glyphs=glyphs.GLYPHS[args.glyphs],
        )
    )


#: how many cycles the catalogue of the six shapes shows: enough for the sample &
#: hold to be a staircase, few enough that a triangle is still a triangle
GRID_CYCLES = 6.0


def _lfo_grid(
    waves: list[int],
    speed: int,
    delay: int,
    cycles: float | None,
    seconds: float | None,
    width: int,
    height: int,
    glyph_set=glyphs.BRAILLE,
) -> str:
    """The shapes of the chosen waves, side by side, with one caption under them.

    Six full figures are 95 lines of axes; two by three of them are one picture of
    the six, which is what a reader comparing a rise with a fall actually wants.
    """
    blocks = [
        (
            f"{wave}  {lfo.WAVEFORMS[wave]}",
            lfo.waveform_curve(
                wave,
                speed,
                # six cycles, not two: the sample & hold takes a new value once per
                # cycle, so over two of them it is two steps and not a staircase
                cycles=cycles if cycles is not None else GRID_CYCLES,
                seconds=seconds,
                delay=delay,
                samples=4 * width,
            ),
        )
        for wave in waves
    ]
    caption = (
        f"  {len(waves)} shapes · speed {speed} ({lfo.frequency(speed):.4g} Hz) · "
        f"{(cycles or GRID_CYCLES):g} cycles each"
    )
    if seconds is not None:
        caption = f"  {len(waves)} shapes · {lfo.time_label(seconds)} across"
    return lfo.grid(blocks, width=width, height=height, glyphs=glyph_set) + "\n" + caption


def cmd_lfo(args: argparse.Namespace) -> int:
    """The LFO of a voice, the reference of it, and the figures of its two laws."""
    kind = args.lfo_kind
    width = args.width if args.width is not None else 72
    height = args.height if args.height is not None else 8
    settings = None
    header = None
    wave_spec = getattr(args, "wave", None)
    speed_arg = getattr(args, "speed", None)
    delay_arg = getattr(args, "delay", None)
    cycles = getattr(args, "cycles", None)
    seconds = getattr(args, "seconds", None)
    try:
        for option, value in (("--cycles", cycles), ("--seconds", seconds)):
            if value is not None and not math.isfinite(value):
                raise ValueError(f"{option} needs a finite number, not {value}")
        if not args.plot and any(
            value is not None for value in (args.width, args.height, cycles, seconds)
        ):
            raise ValueError(
                "--cycles, --seconds, --width and --height shape the figure: "
                "they need --plot"
            )
        # the number is checked first: 100 is wrong whichever form asked for it
        for name, value in (("speed", speed_arg), ("delay", delay_arg)):
            if value is not None and not 0 <= value <= 99:
                raise ValueError(f"the LFO {name} is 0-99, not {value}")
        if not args.plot and (wave_spec or speed_arg is not None or delay_arg is not None):
            # without a figure these changed nothing but the legend line under it:
            # the reference already holds every wave and every speed
            raise ValueError(
                "--wave, --speed and --delay shape the figure: they need --plot "
                "(the reference below holds all six waves and every speed)"
            )
        if args.no_table and not args.plot:
            raise ValueError("--no-table prints the figure only: it needs --plot")
        if args.plot and (width < 20 or (args.height or 11) < 5):
            raise ValueError("the plot needs at least --width 20 and --height 5")
        if cycles is not None and seconds is not None:
            raise ValueError(
                "--cycles and --seconds are two ways of saying one window: pick one"
            )
        if cycles is not None and cycles <= 0:
            raise ValueError(f"--cycles is a positive number of cycles, not {cycles}")
        if seconds is not None and seconds <= 0:
            raise ValueError(f"--seconds is a positive time, not {seconds}")

        _machine(args, "lfo")
        # --- the two laws of the model --------------------------------------
        if kind == "rates":
            if args.quiet:
                # one row: the law read at its two ends
                print(
                    f"speed 0 = {lfo.frequency(0):.4g} Hz "
                    f"({lfo.time_label(lfo.period(0))} a cycle) · "
                    f"speed 99 = {lfo.frequency(99):.4g} Hz "
                    f"({lfo.time_label(lfo.period(99))} a cycle)"
                )
                return 0
            if not (args.plot and args.no_table):
                print("\n".join(
                    [
                        "LFO · the speed of the low frequency oscillator, 0-99",
                        "",
                        *_lfo_speed_block(),
                    ]
                ))
            if args.plot:
                if not args.no_table:
                    print()
                _lfo_figure(
                    args,
                    [lfo.rate_curve()],
                    "Hz",
                    0.0,
                    50.0,
                    y_ticks=[0, 10, 20, 30, 40, 50],
                    ticks=[(0.0, "0"), (25.0, "25"), (50.0, "50"), (99.0, "99")],
                )
            return 0
        if kind == "ramps":
            if args.quiet:
                hold0, ramp0 = lfo.delay_times(0)
                hold9, ramp9 = lfo.delay_times(99)
                print(
                    f"delay 0 = none · delay 99 = {lfo.time_label(hold9)} held "
                    f"+ {lfo.time_label(ramp9)} of ramp = "
                    f"{lfo.time_label(hold9 + ramp9)}"
                )
                return 0
            if args.plot and not args.delays:
                raise ValueError("--plot for 'lfo ramps' needs at least one DELAY (0-99)")
            wanted = _delays_of(",".join(args.delays))
            lines = ["LFO · the delay: what it holds, and what it ramps"]
            if wanted:
                for delay in wanted:
                    hold, ramp = lfo.delay_times(delay)
                    if not hold and not ramp:
                        lines.append(
                            f"  delay {delay:>3} · none: the modulation is there "
                            "from the first instant"
                        )
                    else:
                        lines.append(
                            f"  delay {delay:>3} · nothing for "
                            f"{lfo.time_label(hold)}, then a ramp of "
                            f"{lfo.time_label(ramp)} · "
                            f"{lfo.time_label(hold + ramp)} in all"
                        )
            else:
                lines += ["", *_lfo_delay_block()[2:-2]]
            if not (args.plot and args.no_table):
                print("\n".join(lines))
            if args.plot and wanted:
                if not args.no_table:
                    print()
                curves = [lfo.delay_curve(delay) for delay in wanted]
                span = max(point[0] for curve in curves for point in curve.points)
                _lfo_figure(
                    args,
                    curves,
                    "depth",
                    0.0,
                    1.0,
                    y_ticks=[0, 0.25, 0.5, 0.75, 1],
                    ticks=lfo.time_ticks(span),
                )
            return 0

        # --- one voice of a dump --------------------------------------------
        if kind == "voice":
            bundle = _one(args.paths[0])
            if bundle is None:
                return 2
            found = [
                voice
                for voice in bundle.voices
                if _named_by(voice, getattr(args, "slot", None))
                or (
                    getattr(args, "name", None)
                    and args.name.lower() in voice.name.lower()
                )
            ]
            if len(found) != 1:
                raise ValueError(
                    f"{len(found)} voices match, --slot/--name must pick exactly one"
                    + "".join(f"\n  {v.slot_label:>3s} {v.name}" for v in found[:10])
                )
            voice = found[0]
            settings = lfo.Settings.of(voice, bundle.supplement_for(voice))
            header = f"LFO {voice.slot_label} · {voice.name}"

        wave_texts = wave_spec or (
            [str(settings.wave)] if settings else ["all"]
        )
        waves: list[int] = []
        for text in wave_texts:
            for word in text.split(","):
                word = word.strip()
                if word.lower() in ("all", "*"):
                    waves.extend(range(len(lfo.WAVEFORMS)))
                else:
                    waves.append(lfo.waveform_of(word))
        waves = list(dict.fromkeys(waves))
        if settings is not None and settings.wave >= len(lfo.WAVEFORMS):
            _refuse(f"the voice holds waveform {settings.wave}, which is not "
                "one of the six: --wave names the one to draw")
            waves = [wave for wave in waves if wave < len(lfo.WAVEFORMS)]
        speed = (
            speed_arg
            if speed_arg is not None
            else (settings.speed if settings else lfo.DEFAULT_SPEED)
        )
        delay = (
            delay_arg
            if delay_arg is not None
            else (settings.delay if settings else lfo.DEFAULT_DELAY)
        )
    except ValueError as problem:
        _refuse(f"{problem}")
        return 2

    if args.quiet:
        if settings is not None:
            # the operators that hear the tremolo, not their six sensitivities: the
            # row has to fit the report for a ten-character voice name
            heard = ",".join(str(op) for op in settings.tremolo_operators)
            tremolo = f"AMD {settings.amp_mod_depth}"
            tremolo += f"×AMS {heard}" if heard else " (silent)"
            parts = [
                settings.waveform,
                f"{lfo.frequency(settings.speed):.4g} Hz",
                f"delay {settings.delay}",
                f"PMD {settings.pitch_mod_depth}×{settings.pitch_mod_sensitivity}",
                tremolo,
                f"sync {'on' if settings.sync else 'off'}",
            ]
            if settings.mode:
                parts.append(settings.mode)
            # the row fits the report like every other line: the label of a sheet
            # (`LFO 11 · E.PIANO 1`) and seven short fields
            print(f"{header} · " + " · ".join(parts))
            return 0
        # the item of the reference is one waveform and what it does
        for index, name in enumerate(lfo.WAVEFORMS):
            print(f"{index} {name} · {LFO_WAVEFORM_GLOSS[index]}")
        return 0
    if not (args.plot and args.no_table):
        if settings is None:
            # the waveforms are this kind's answer: a speed 0-99 in hertz and the
            # delay are the two laws, and they are `rates` and `ramps`
            print("\n".join(_lfo_identity()))
            print()
            if not args.plot or len(waves) > 1:
                # the six shapes, side by side: one picture before the words
                print(_lfo_grid(waves, speed, delay, cycles, seconds,
                                width if args.width is not None else 45,
                                args.height if args.height is not None else 8,
                                glyphs.GLYPHS[args.glyphs]))
                print()
            print(
                "a voice    `dxconvey instrument lfo voice FILE --slot N` reads the\n"
                "           LFO of one voice of a dump: the only place a file can\n"
                "           say what it does with it\n"
                "more       `instrument lfo rates` for a speed 0-99 in hertz and\n"
                "           in seconds, `instrument lfo ramps` for the delay;\n"
                "           docs/instrument/lfo.md, and docs/instrument/operators.md\n"
                "           §6.4 for the operator's side"
            )
            if args.plot:
                print()
        else:
            print(header or "LFO")
            for line in settings.describe():
                print("  " + line)
            if args.plot:
                print()

    # the LFO of a voice, drawn as what it does to the sound: the vibrato in cents
    # (the model has the number), the tremolo as the shape of the carve (it has no
    # measured depth to print), and neither as a line instead of a flat curve
    if settings is not None and args.plot and len(waves) == 1:
        drawn = waves[0]
        # Overrides shape the figure, not the source settings printed in the sheet.
        figure_settings = replace(settings, speed=speed, delay=delay)
        if settings.vibrato:
            curve = lfo.cents_curve(figure_settings, wave=drawn, cycles=cycles or 2.0,
                                    seconds=seconds, samples=4 * width)
            span = curve.points[-1][0]
            limit = lfo.axis_limit(lfo.pitch_cents(settings))
            _lfo_figure(
                args, [curve], "cent", -limit, limit,
                y_ticks=[-limit, -limit / 2, 0.0, limit / 2, limit],
                ticks=lfo.time_ticks(span, lfo.period(speed) if seconds is None else None),
            )
        if settings.tremolo:
            if settings.vibrato:
                print()
            plain = lfo.waveform_curve(drawn, speed, cycles=cycles or 2.0,
                                       seconds=seconds, delay=delay, samples=4 * width)
            curve = lfo.Series(
                name=(
                    f"level · AMD {settings.amp_mod_depth} × AMS "
                    + "/".join(str(settings.ams[op]) for op in range(1, 7))
                    + f" · a tremolo on OP{' OP'.join(str(op) for op in settings.tremolo_operators)}"
                ),
                points=plain.points,
                step=plain.step,
            )
            span = curve.points[-1][0]
            _lfo_figure(
                args, [curve], "mod", -1.0, 1.0,
                y_ticks=[-1.0, -0.5, 0.0, 0.5, 1.0],
                ticks=lfo.time_ticks(span, lfo.period(speed) if seconds is None else None),
            )
        if not settings.vibrato and not settings.tremolo:
            print("figures    none: the pitch needs PMD × sensitivity and the level")
            print("           needs AMD × AMS on an operator that sounds, and one of")
            print("           them is missing · docs/instrument/lfo.md §5")
        return 0

    for index, wave in enumerate(waves):
        if len(waves) > 1:
            # the grid is the figure of several waves, drawn above with the text;
            # with --no-table it is the whole answer
            if args.plot and args.no_table and not index:
                print(_lfo_grid(waves, speed, delay, cycles, seconds,
                                width if args.width is not None else 45,
                                args.height if args.height is not None else 8,
                                glyphs.GLYPHS[args.glyphs]))
            continue
        curve = lfo.waveform_curve(
            wave,
            speed,
            cycles=cycles if cycles is not None else 2.0,
            seconds=seconds,
            delay=delay,
            samples=4 * width,
        )
        if args.plot:
            if index:
                print()
            span = curve.points[-1][0]
            step = lfo.period(speed) if seconds is None else None
            _lfo_figure(
                args,
                [curve],
                "mod",
                -1.0,
                1.0,
                y_ticks=[-1, -0.5, 0, 0.5, 1],
                ticks=lfo.time_ticks(span, step),
            )
    return 0


def cmd_show_performance(args: argparse.Namespace) -> int:
    """The one-line rows of the performances of one dump, or their sheets."""
    sheet = args.sheet
    if args.quiet and (sheet or args.describe):
        _refuse("-q prints one line per performance: it takes no --sheet, "
            "--describe")
        return 2
    if args.all and (args.slot or args.name):
        _refuse("--all widens the list: with --slot or --name the filter "
            "already names the performances it wants")
        return 2
    for number in args.slot or ():
        if not 1 <= number <= 32:
            _refuse(f"the performance slot is 1-32, not {number}")
            return 2
    if args.per_voice and not sheet:
        _refuse("--per-voice needs --sheet: it changes the fractional key-scaling figure")
        return 2
    bundle = _one(args.paths[0])
    if bundle is None:
        return 2
    refused = _refuse_unread(bundle)
    if refused is not None:
        return refused

    wanted = set(args.slot or ())
    chosen_performances = []
    missing_slots = {"A": set(), "B": set()}
    skipped = 0
    for perf in bundle.performances:
        # a slot named by number is an explicit question, and so is a name: the
        # default leaves the empty slots out, but the filter has already said what
        # it wants (the same rule as `show voice --slot 47`, a factory INIT voice)
        if not wanted and not args.name and perf.is_init and not args.all:
            continue
        if args.name and args.name.lower() not in perf.name.lower():
            continue
        if wanted and (perf.position if perf.standalone else perf.slot) not in wanted:
            # a performance of the edit buffer has no slot: the number names the
            # position in the file, as `--slot` does for a voice of a single voice
            # dump (`_named_by`)
            continue
        if sheet and not args.describe:
            missing = [(part, slot) for part, slot in zip("AB", perf.voice_slots)
                       if not bundle.voice_at(slot)]
            if missing:
                for part, slot in missing:
                    missing_slots[part].add(slot)
                skipped += 1
                continue
        chosen_performances.append(perf)
    found = len(chosen_performances)
    if found and not sheet and not args.describe:
        print("\n".join(report._performance_inventory_lines(
            bundle, chosen_performances, include_init=args.all or bool(wanted or args.name),
            quiet=args.quiet)))
        return 0 if bundle.ok else 1
    sheets = []
    for perf in chosen_performances:
        if args.describe:
            sheets.append(describe_performance(bundle, perf))
        else:
            sheets.append(
                render_performance_full(bundle, perf,
                                        per_voice=getattr(args, "per_voice", False),
                                        voice_appendices=False)
            )
    if sheets:
        if len(chosen_performances) > 1 and not args.quiet and not wanted and not args.name:
            print(report.performance_list_header(chosen_performances))
        print("\n".join(sheets) if not sheet else "\n\n".join(sheets))
    if skipped:
        reason = "; ".join(
            f"voice {part} is not in the dump "
            f"({'slot' if len(slots) == 1 else 'slots'} {', '.join(map(str, sorted(slots)))})"
            for part, slots in missing_slots.items() if slots
        )
        prefix = (f"{plural(skipped, 'performance')} not shown" if found
                  else "no performance sheet")
        _refuse(f"{prefix}: {reason}; the default listing shows the "
                "performance settings without the voices")
        return 0 if found else 1
    if not found:
        if not (args.name or wanted) and not bundle.performances:
            # no filter and nothing to filter: the dump holds no performance at all
            _refuse(f"{bundle.path.name} holds no performance")
        elif not (args.name or wanted) and all(p.is_init for p in bundle.performances):
            _refuse(f"no performance is programmed in {bundle.path.name} "
                f"({plural(len(bundle.performances), 'empty slot')})"
                + ("" if args.all else "; --all lists them"))
        else:
            _refuse("no programmed performance matches"
                + (f" --name {args.name!r}" if args.name else "")
                + (
                    " --slot " + ", ".join(str(number) for number in sorted(wanted))
                    if wanted
                    else ""
                ))
        return 1
    return 0


def _refuse_unread(bundle: Bundle) -> int | None:
    """Stop on a file this tool cannot report on, naming the reason.

    Three cases, all of them a file with nothing to report: a block of another
    machine (a TX802 performance, a DX11 voice, a four-operator bank), a file
    with no block at all (empty, junk, a lone parameter change), and a file whose
    framing is broken before a message could be read.  The inventory of such a
    file would be a report of zeros — and a line like *"not in this dump: micro
    tuning"* is a claim about a file nobody read.  ``None`` means there is
    something to report on.
    """
    if bundle.has_content:
        return None
    if bundle.unread_blocks:
        _refuse(bundle.unread_sentence())
        return 1
    if bundle.dump.messages:
        # A dump request, or a lone parameter change: no block to report, but a
        # message the message table can name.  It is not an empty file.
        return None
    if not bundle.blob:
        reason = "the file is empty"
    elif bundle.dump.problems:
        reason = "the file is malformed: " + bundle.dump.problems[0]
    else:
        reason = "the file holds no DX7/DX7II data"
    _refuse(f"{bundle.path.name}: {reason}")
    return 1


def _brief(name: str, text: str) -> list[str]:
    """`FILE: what it holds`, wrapped under the text it introduces.

    The classification of a file is assembled from the blocks it holds, so it grows
    with the file: a dump of three block kinds can reach **192 columns** unwrapped,
    and the line is printed by `-q` on three verbs.  The name stays on the first line,
    so a script still finds it, and the continuation hangs under the classification.
    A ` · ` separator never starts a line, the way it never does in a register.
    """
    lead = f"{name}: "
    held = text.replace(" · ", "\x00· ")
    wrapped = (
        textwrap.wrap(
            held,
            REPORT_WIDTH,
            initial_indent=lead,
            subsequent_indent=" " * len(lead),
            break_on_hyphens=False,
            break_long_words=False,
        )
        or [lead.rstrip()]
    )
    return [line.replace("\x00", " ") for line in wrapped]


def cmd_show_summary(args: argparse.Namespace) -> int:
    """The numbers of one dump: the glance, with no entity listed."""
    if len(args.paths) > 1:
        _refuse(f"show reads one dump at a time: `{_LIST_KIND}` is the kind "
            f"that takes several files (got {len(args.paths)})")
        return 2
    bundle = _one(args.paths[0])
    if bundle is None:
        return 2
    refused = _refuse_unread(bundle)
    if refused is not None:
        return refused
    if args.quiet:
        print("\n".join(_brief(bundle.path.name, bundle.classification)))
    else:
        print(render_brief(bundle, entities=False), end="")
    if not bundle.ok:
        _refuse(f"{bundle.path.name} has malformed content")
        return 1
    return 0


def cmd_show_all(args: argparse.Namespace) -> int:
    """The composed inventory of one dump, or its quiet identity row."""
    if len(args.paths) > 1:
        _refuse(f"show reads one dump at a time: `{_LIST_KIND}` is the kind "
            f"that takes several files (got {len(args.paths)})")
        return 2

    bundle = _one(args.paths[0])
    if bundle is None:
        return 2
    refused = _refuse_unread(bundle)
    if refused is not None:
        return refused

    if args.quiet:
        print("\n".join(_brief(bundle.path.name, bundle.classification)))
    else:
        print(render_text(bundle), end="")

    if not bundle.ok:
        _refuse(f"{bundle.path.name} has malformed content")
        return 1
    return 0


def cmd_show_sysex(args: argparse.Namespace) -> int:
    """The SysEx messages of one dump: one row per message."""
    if args.op != 1 and not args.slot:
        # the operator is a column of a valued table: without a record to read there is
        # nothing for it to choose, and an option that cannot change the answer is
        # refused by name
        _refuse("--op picks one operator of a voice: it needs --slot")
        return 2
    if args.slot and args.quiet:
        _refuse("-q prints one row per message: it takes no --slot")
        return 2
    if args.slot and not 1 <= args.op <= 6:
        _refuse(f"the operator is 1-6, not {args.op}")
        return 2
    if args.slot:
        # the range is checked before the file is read, and it is the range of the kind
        # the number belongs to: the same sentence `show voice` and `show performance`
        # give for a slot they do not have
        high = 64  # a voice slot; a performance-only file is capped below
        for number in args.slot:
            if not 1 <= number <= high:
                _refuse(f"the voice slot is 1-{high}, not {number}")
                return 2
    bundle = _one(args.paths[0])
    if bundle is None:
        return 2
    refused = _refuse_unread(bundle)
    if refused is not None:
        return refused
    tables, code = _valued(bundle, list(dict.fromkeys(args.slot or ())), args.op) \
        if args.slot else ("", None)
    if code is not None:
        return code
    if args.quiet:
        # one row per message: the items of this sheet are the messages, and the line
        # `FILE: what it holds` is the answer of `-q show`, not of `-q show sysex`
        print("\n".join(sysex_rows(bundle)))
    else:
        print(render_sysex(bundle))
        if tables:
            print()
            print(tables)
    if not bundle.ok:
        _refuse(f"{bundle.path.name} has malformed content")
        return 1
    return 0


def _valued(bundle, slots: list[int], op: int) -> tuple[str, int | None]:
    """The same tables, with the bytes of the entities `--slot` named beside each row.

    A figure of one column is the file's messages; the *values* of a message live in the
    records it carries, and a bank carries 32 of them — so the fourth column needs a
    subject, and `--slot` is the one option that names an entity of a sheet (*the same
    sheet, of one entity*).  Voices first, because a dump of voices is
    what a reader weighs against the manual's chart; a file that holds no voice is read as
    the performances it holds, and the heading says which.

    The refusal comes back as a code, before the figure is printed: an answer that is half
    drawn and half refused is the shape this tool does not have.
    """
    if bundle.voices:
        found = {
            (voice.position if voice.standalone else voice.global_slot): voice
            for voice in bundle.voices
        }
        kind, name, heading = "voice", "voice", dx7.voice_heading
    else:
        found = {
            (perf.position if perf.standalone else perf.slot): perf
            for perf in bundle.performances
        }
        kind, name, heading = "performance", "performance", dx7.performance_heading
    if not found:
        _refuse(f"{bundle.path.name} holds no {name}: --slot has nothing to read")
        return "", 1
    if kind == "performance":
        beyond = [number for number in slots if number > 32]
        if beyond:
            _refuse(
                "the performance slot is 1-32, not "
                + ", ".join(str(number) for number in beyond)
            )
            return "", 2
    missing = [number for number in slots if number not in found]
    if missing:
        held = sorted(found)
        if len(held) == 1:
            where = f"slot {held[0]}"
        elif held == list(range(held[0], held[-1] + 1)):
            where = f"slots {held[0]}-{held[-1]}"
        else:
            where = "slots " + ", ".join(str(number) for number in held)
        _refuse(
            f"no {name} in slot "
            + ", ".join(str(number) for number in missing)
            + f": {bundle.path.name} holds {where}"
        )
        return "", 1
    sections = []
    for number in slots:
        entity = found[number]
        table = (
            memory_module.voice_values(
                entity, op=op, supplement=bundle.supplement_for(entity)
            )
            if kind == "voice"
            else memory_module.performance_values(entity)
        )
        sections.append(f"{heading(entity)}\n\n{table}")
    return "\n\n".join(sections), None


def cmd_recipe(args: argparse.Namespace) -> int:
    """The recipe of one or more performances: what the target must be told.

    One dump, like every verb that is not a search: the recipe of a performance is a
    statement about one file.  A dump that holds no performance is a reading (exit 1),
    not a mistake; a slot the dump does not hold is said with the slots it has; and
    nothing is written — the two DX7 voices the instances load are the `convert` verb's
    work, and the sheet says so.
    """
    target = recipe_module.TARGETS[args.target]
    bundle = _one(args.path)
    if bundle is None:
        return 2
    refused = _refuse_unread(bundle)
    if refused is not None:
        return refused
    try:
        slots = _chosen_slots(args.slot, "performances")
    except ValueError as problem:
        _refuse(f"{problem}")
        return 2
    performances = bundle.performances
    if not performances:
        _refuse(f"{bundle.path.name} holds no performance: a recipe needs one")
        return 1
    # a slot at the factory default is a performance nobody programmed: its recipe
    # would be the initial voice on one instance, and printing thirty of them beside
    # the one that was written is the kind of answer that hides the file
    programmed = [perf for perf in performances if not perf.is_init]
    if slots:
        chosen = [
            perf
            for perf in programmed
            if (perf.position if perf.standalone else perf.slot) in slots
        ]
        missing = sorted(slots - {perf.slot for perf in chosen})
        if missing:
            defaults = [perf.slot for perf in performances if perf.slot in missing]
            _refuse(
                "no performance to reconstruct in slot"
                + ("" if len(missing) == 1 else "s")
                + " "
                + ", ".join(str(number) for number in missing)
                + (
                    ": "
                    + ("it is" if len(defaults) == 1 else "they are")
                    + " at the factory default"
                    if defaults
                    else f": {bundle.path.name} holds {len(performances)}"
                )
            )
            return 1
    else:
        chosen = programmed
        if not chosen:
            _refuse(
                f"{bundle.path.name} holds {len(performances)} performance slots and all "
                "of them are at the factory default: there is nothing to reconstruct"
            )
            return 1
    try:
        blocks = [
            "\n".join(recipe_module.render(bundle, perf, target, quiet=args.quiet))
            for perf in chosen
        ]
    except recipe_module.SourceError as problem:
        _refuse(f"{bundle.path.name}: {problem}")
        return 1
    # Build every selected answer before printing: a broken later performance must
    # not leave a partial batch that looks like a successful reconstruction.
    if not any(blocks):
        _refuse(f"{bundle.path.name}: no controller settings to list for the selected performances")
        return 1
    print("\n\n".join(block for block in blocks if block), end="\n")
    if not bundle.ok:
        _refuse(f"{bundle.path.name} has malformed content")
        return 1
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    """Which voices of a set of dumps answer the query, and where they are.

    The criteria are read and checked **before** the files: a word outside the vocabulary
    is a mistake in the command line (exit 2), and reading fifteen dumps to then refuse
    the question would be work spent on the wrong thing.  A file the tool does not read is
    named and skipped, as `show counts` does: an answer about the rest of the set is worth
    more than no answer, and a row of zeros would be an answer nobody gave.
    """
    try:
        criteria = search_module.make(
            tuple(args.sound_type or ()), args.name, tuple(args.sounds or ())
        )
    except ValueError as problem:
        _refuse(f"{problem}")
        return 2
    bundles = _dumps(args.paths)
    if bundles is None:
        return 2
    readable = []
    skipped = []
    for bundle in bundles:
        if _refuse_unread(bundle) is not None:
            skipped.append(bundle.path.name)
            continue
        readable.append(bundle)
    found = search_module.hits(readable, criteria)
    if not found:
        where = f"{len(readable)} dump{'' if len(readable) == 1 else 's'}"
        _refuse(f"no voice matches {criteria.says()} in {where}")
        return 1
    print("\n".join(search_module.render(found, quiet=args.quiet)), end="\n")
    if skipped:
        _refuse(f"{len(skipped)} dump{'' if len(skipped) == 1 else 's'} not searched: "
            + ", ".join(skipped))
    return 0


def cmd_show_counts(args: argparse.Namespace) -> int:
    """One row per dump, and the totals: the audit of a whole set of banks.

    The table exists to be compared with a published one, so it prints nothing the
    dumps do not hold: the description of a bank is the author's words and stays
    where it is.  A file the tool does not read is named and left out, and the
    rest are still counted: an audit of a set does not stop at the first stranger,
    and a row of zeros would be an answer nobody gave.
    """
    bundles = _dumps(args.paths)
    if bundles is None:
        return 2
    readable: list[Bundle] = []
    skipped: list[str] = []
    for bundle in bundles:
        if _refuse_unread(bundle) is not None:
            skipped.append(bundle.path.name)
            continue
        readable.append(bundle)
    if readable:
        print(render_counts(readable, quiet=args.quiet), end="")
    if skipped:
        _refuse(f"{len(skipped)} dump{'' if len(skipped) == 1 else 's'} "
            "not counted: " + ", ".join(skipped))
    malformed = [bundle.path.name for bundle in readable if not bundle.ok]
    if malformed:
        _refuse("malformed content in " + ", ".join(malformed))
    return 1 if skipped or malformed else 0


def cmd_show_records(args: argparse.Namespace) -> int:
    """The instrument-level records of one kind, as far as the tool reads them."""
    bundle = _one(args.paths[0])
    if bundle is None:
        return 2
    refused = _refuse_unread(bundle)
    if refused is not None:
        return refused
    print(render_records(bundle, args.group, header=not args.quiet), end="")
    if not bundle.ok:
        _refuse(f"{bundle.path.name} has malformed content")
        return 1
    if not has_records(bundle, args.group):
        # the report on stdout already says the file holds none; the exit code is
        # the same verdict for a script, as `show performance` gives it
        return 1
    return 0


def cmd_description(args: argparse.Namespace) -> int:
    """How a voice is described, in words: the tag, the behaviour, the confidence."""
    _machine(args, "description")
    print("\n".join(taxonomy.reference_lines(quiet=args.quiet)), end="")
    print()
    return 0


def cmd_behaviour(args: argparse.Namespace) -> int:
    """The fourteen axes of behaviour, and the rule behind every word."""
    if args.quiet and args.verbose:
        _refuse("-q prints one row per item: it takes no --verbose")
        return 2
    _machine(args, "behaviour")
    print("\n".join(taxonomy.behaviour_lines(quiet=args.quiet, verbose=args.verbose)), end="")
    print()
    return 0


def cmd_sound_type(args: argparse.Namespace) -> int:
    """How the tag is decided: the cells, the neighbourhood, the name."""
    if args.quiet and args.verbose:
        _refuse("-q prints one row per item: it takes no --verbose")
        return 2
    _machine(args, "sound-type")
    print("\n".join(taxonomy.sound_type_lines(quiet=args.quiet, verbose=args.verbose)), end="")
    print()
    return 0


def cmd_memory(args: argparse.Namespace) -> int:
    """What a voice, a performance and a file are made of: the instrument's structure."""
    if args.topic is not None and args.topic not in memory_module.KINDS:
        # the tool's own sentence, not a usage block: a kind is a word, and a word
        # that is not one of them is answered with the ones that are
        _refuse(
            f"{_diagnostic_token(args.topic)} is not a kind of `instrument memory`"
            "\n  the kinds are: " + ", ".join(memory_module.KINDS)
        )
        return 2
    if args.details and args.quiet:
        # `-q` is the outermost depth and adds no row of its own: an option that cannot
        # change the answer is refused by name, never dropped
        _refuse("-q prints one row per kind: it takes no --details")
        return 2
    if args.details and args.topic in ("data", "map"):
        # an option that cannot change the answer is refused by name, never ignored,
        # and the sentence says the reason of *this* kind: neither opens a block —
        # `data` lists them and `map` draws how they stand, so there is no field to find
        _refuse(
            "--details needs a block whose fields share a byte: "
            + (
                "`instrument memory data` lists the blocks and opens none of them"
                if args.topic == "data"
                else "`instrument memory map` shows how the blocks stand to each "
                     "other, not what is inside one"
            )
            + f", so it adds nothing to `instrument memory {args.topic}`"
        )
        return 2
    if args.details and args.topic == "performance":
        # the record gives every field a byte of its own, so there is no mask to add:
        # the figure of `--details` would print the same 26 rows again
        _refuse(
            "--details needs a block whose fields share a byte: the performance gives "
            "every field one of its own, so it adds nothing to "
            "`instrument memory performance`"
        )
        return 2
    kinds = [args.topic] if args.topic else list(memory_module.KINDS)
    _machine(args, "memory")
    for index, kind in enumerate(kinds):
        if index and not args.quiet:
            print()
        text = (
            memory_module.KINDS[kind](details=args.details and not args.quiet)
            if kind in ("voice", "performance")
            else memory_module.KINDS[kind]()
        )
        # `-q` is one row per item, and the items are the kinds: a line written for
        # that depth, not the first physical line of the figure — which for `voice`
        # would stop at `packed in a`
        print(memory_module.TITLES[kind] if args.quiet else text)
    return 0


def cmd_algorithm(args: argparse.Namespace) -> int:
    if args.used and not args.source:
        _refuse("--used needs the dump to look in: --in FILE.syx")
        return 2
    bundle: Bundle | None = None
    if args.source:
        bundle = _one_dump(args.source)
        if bundle is None:
            return 2
    numbers = (
        _used_algorithms([bundle])
        if args.used and bundle is not None
        else None
    )
    # a number the instrument does not have stops before anything is printed
    try:
        if numbers is None:
            numbers = _algorithm_numbers(args.numbers)
        selected = [algorithms.by_number(number) for number in numbers]
    except ValueError as problem:
        _refuse(f"{problem}")
        return 2

    _machine(args, "algorithm")
    if bundle is not None:
        # the sheets of this dump, each of them saying what it does with them
        print(render_algorithms(bundle, numbers, quiet=args.quiet), end="")
        return 0

    if not args.quiet:
        # which factory set the notes mean, once, before the sheets
        print(textwrap.fill(
            algorithms.FACTORY_SET, REPORT_WIDTH,
            initial_indent="  ", subsequent_indent="  ",
        ))
        print()
    for index, alg in enumerate(selected):
        if index and not args.quiet:
            print()
        print(algorithms.summary(alg) if args.quiet else algorithms.describe(alg))
    return 0


def cmd_tuning_voice(args: argparse.Namespace) -> int:
    """``tuning voice FILE --slot N``: the measure of one voice."""
    key = intonation.REFERENCE_KEY if args.key is None else args.key
    snap = intonation.OFF_CENTS if args.snap is None else args.snap
    if not math.isfinite(snap):
        _refuse(f"--snap needs a finite number, not {snap}")
        return 2
    if not 0 <= key <= 127:
        _refuse(f"no MIDI note {key}, the notes are 0..127")
        return 2
    if snap < 0:
        _refuse(f"--snap takes cents, not {snap}")
        return 2
    bundle = _one(args.paths[0])
    if bundle is None:
        return 2
    found = [voice for voice in bundle.voices if _named_by(voice, args.slot)]
    if len(found) != 1:
        _refuse(f"{len(found)} voices match --slot {args.slot} in "
            f"{bundle.path.name}: a bank of a DX7II holds 64 voices, 1-64")
        return 1
    voice = found[0]
    reading = intonation.read(
        voice,
        bundle.supplement_for(voice),
        key=key,
        off_cents=snap,
    )
    if args.quiet:
        # `-q` is one row per item: the carriers are the items, the verdict and the
        # notes are what the full answer wraps around them
        print("\n".join(intonation.carrier_rows(reading)))
        return 0
    _machine(args, "tuning voice")
    where = (
        f"voice {voice.slot_label}  {voice.name}"
        f"   algorithm {voice.algorithm + 1}"
    )
    print("\n".join(intonation.lines(reading, where)))
    return 0


def cmd_tuning_presets(args: argparse.Namespace) -> int:
    """The thirteen intonations, one sheet each (or one row with -q)."""
    presets = len(dx7.MICRO_TUNINGS)
    if args.used and not args.source:
        _refuse("--used needs the dump to look in: --in FILE.syx")
        return 2

    bundle: Bundle | None = None
    counts: list[tuple[str, int, int]] = []
    if args.source:
        bundle = _one_dump(args.source)
        if bundle is None:
            return 2
        counts = microtuning.usage_counts([bundle]) or []

    if args.used:
        # the intonations this dump selects, in the instrument's own order
        numbers = [
            index + 1
            for index in range(presets)
            if any(label == dx7.microtuning_name(index) for label, *_ in counts)
        ]
        if not numbers:
            _refuse(f"no performance of {bundle.path.name} selects an intonation")
            return 1
    else:
        try:
            numbers = _numbers(args.presets, list(range(1, presets + 1)), "micro tuning")
        except ValueError as problem:
            _refuse(f"{problem}")
            return 2
        for number in numbers:
            if not 1 <= number <= presets:
                _refuse(f"no micro tuning {number}, the presets are 1..{presets}")
                return 2

    def bridge(number: int, with_file: bool = True) -> str:
        """What this dump does with one intonation, from the same counting the
        generated document takes its statistics from (a bundle is in hand here).

        ``with_file=False`` is the quiet row: the dump is the command line, and
        repeating its name on thirteen lines took the longest of them to 133
        columns.
        """
        name = dx7.microtuning_name(number - 1)
        stored, live = next(
            ((stored, live) for label, stored, live in counts if label == name),
            (0, 0),
        )
        where = f" in {bundle.path.name}" if with_file else ""
        if not stored:
            return f"no performance{where} selects it"
        bridge_text = (
            f"selected by {plural(stored, 'performance')}{where}"
            if with_file
            else plural(stored, "performance")
        )
        if live != stored and number - 1 != 0:
            # the stored table and the switch are two facts: the first is in the
            # file, the second is what makes the instrument leave equal temperament.
            # Equal temperament itself is not switched on: it is the default.
            bridge_text += (
                f" ({live} with Micro Tuning on)" if live
                else " (none with Micro Tuning on)"
            )
        return bridge_text


    everything = not args.presets and not args.used
    if everything and not args.quiet and not args.plot:
        # thirteen figures are the wrong shape for "all of them at once": the
        # question there is how they compare, and a table answers it in fourteen
        # lines instead of a hundred and eleven
        _machine(args, "tuning presets")
        print("\n".join(microtuning.presets_table()))
        return 0

    # the legend of the figure is said once, before the first one it explains
    first_figure = next(
        (
            number
            for number in numbers
            if dx7.microtuning_deviation(number - 1, 0) is not None
        ),
        None,
    )
    _machine(args, "tuning presets")
    for index, number in enumerate(numbers):
        if args.quiet:
            # a reference never names a root or a voice: those are the
            # performance's, and `_Preset`'s defaults are not the file's facts
            line = microtuning.summary(number - 1)
            print(
                f"{line} · {bridge(number, with_file=False)}"
                if bundle is not None
                else line
            )
            continue
        if index:
            print()
        print(
            "\n".join(
                microtuning.reference_lines(
                    number - 1, legend=number == first_figure
                )
            )
        )
        if bundle is not None:
            print(f"  {bridge(number)}")
    return 0


def _index_entry(indent: str, label: str, text: str) -> list[str]:
    """One line of the document's index: a command, and what it answers.

    Wrapped at the measure of the report, like the prose the other generated
    documents carry, with the continuation under the text and not under the bullet,
    so the wrapped line still reads as one entry.
    """
    head = f"{indent}* `{label}` — "
    return textwrap.wrap(
        text,
        REPORT_WIDTH,
        initial_indent=head,
        subsequent_indent=" " * (len(indent) + 2),
    )


def _index_kinds(parser: argparse.ArgumentParser, path: str, depth: int) -> list[str]:
    """The kinds under one command, and the kinds a kind has below them.

    A verb whose kinds are words rather than subcommands (`convert`) has no table to
    walk, and its kinds are read from `_positional_kinds` — the same declaration the
    map and the verb's page read, so the index cannot lose one.
    """
    indent = "  " * depth
    nested = _subparsers(parser)
    if nested is None:
        return [
            line
            for kind, text in _positional_kinds(path.split()[0])
            for line in _index_entry(indent, f"{path} {kind}", text)
        ]
    lines: list[str] = []
    texts = _short_help(nested)
    for pseudo in nested._choices_actions:
        if not pseudo.help:  # a group heading, which is a page of its own nowhere
            continue
        label = f"{path} {pseudo.dest}"
        lines.extend(_index_entry(indent, label, texts[pseudo.dest]))
        lines.extend(_index_kinds(nested.choices[pseudo.dest], label, depth + 1))
    return lines


def _markdown_index(parser: argparse.ArgumentParser) -> list[str]:
    """The map of the command line, as the head of the generated reference.

    It walks the parser as `help map` does — the pseudo actions of the subcommand
    tables — so a verb or a kind cannot be missing from the document's index and
    present in the tool, or the other way round.  Without it the document is 1200
    lines with five headings, and the seven verbs appear together nowhere.
    """
    table = _subparsers(parser)
    if table is None:
        return []
    lines: list[str] = []
    texts = _short_help(table)
    for pseudo in table._choices_actions:
        if not pseudo.help:  # the title of a group: a dump, the instrument, …
            if lines:
                lines.append("")
            lines.extend([f"**{pseudo.dest}**", ""])
            continue
        lines.extend(_index_entry("", pseudo.dest, texts[pseudo.dest]))
        lines.extend(_index_kinds(table.choices[pseudo.dest], pseudo.dest, 1))
    return lines


def cli_markdown_document(parser: argparse.ArgumentParser) -> str:
    """The whole command line as the document the repository ships, docs/tool/cli.md.

    Generated from the parser itself, so the document and ``--help`` are the same
    object and cannot drift apart.  What the parser cannot say — the rules that
    hold across the commands — is written here, once, and the test that reruns
    this command keeps the file and the code together.  The head is the map, which
    the parser *can* say: a reference this long needs a way in.
    """
    from .documentation import generated_frontmatter

    lines = [
        generated_frontmatter("cli").rstrip(),
        "",
        "# The command line",
        "",
        "A verb asks a question, a kind names the subject, the options come after",
        "both.  A verb answers **with no options at all**: `show FILE` is the numbers",
        "of a dump, and `instrument` is the machine itself — `instrument memory`",
        "says what a voice is made of, `instrument envelope` how long an envelope",
        "lasts, `instrument lfo` what a speed is worth.",
        "`show counts` is the only kind that takes a list of dumps.",
        "",
        "## The shape",
        "",
        "Six groups, with every",
        "verb and every kind in one line, with the page of each one further down.",
        "It is the shape `dxconvey help map` prints: the same walk of the parser, so",
        "the document and the tool cannot disagree about which commands exist.",
        "",
    ]
    lines.extend(_markdown_index(parser))
    lines.extend(
        [
            "",
            "## The layers",
            "",
            "* **a kind is a different answer, an option is a variation of one** —",
            "  `show sysex`, `show counts`, `instrument lfo rates`,",
            "  `instrument tuning voice` are kinds; `--in` reads the *same* answer",
            "  from a dump;",
            "* **one value per option** — `--name TEXT` or `--name=TEXT`; a value that",
            "  repeats is written again (`--slot 3 --slot 7`, `--in a.syx --in b.syx`);",
            "  options come after the verb and after the kind, and `--` ends them, so a",
            "  file whose name starts with `-` can be named;",
            "* **`-q`, before the verb** — one row per item instead of the sheet, in",
            "  every verb that has a sheet; where the output is already rows it changes",
            "  nothing;",
            "* **the two questions of a reference** — a command that describes the",
            "  instrument (`instrument algorithm`, `instrument tuning`,",
            "  `instrument envelope`, `instrument scaling`, `instrument lfo`) prints",
            "  the reference of the thing itself with no dump at all; `--in` answers the",
            "  second question about a file: which voices use that algorithm, which",
            "  performances select that intonation, which operator's envelope to",
            "  measure. The counts behind those lines leave out the slots that still",
            "  hold the factory INIT content;",
            "* **`N`** — one number, `1,3,5`, repeated, or absent for all of them;",
            "* **`--slot`** — `voice` 1-64 as the DX7II displays it, `performance`",
            "  1-32 of its bank. In a single voice dump there is no slot number and the",
            "  number is the position in the file (1..N), because the file says what the",
            "  voice is, not where it lives;",
            "* **`--name`** — a substring of the name, case insensitive;",
            "* **`--all`** — include the zeroed slots, the factory INIT voices and the",
            "  empty performances, which the default leaves out. A voice dump is never",
            "  left out: with one voice in the file, the voice *is* the subject;",
            "* **the depth** — `show voice` and `show performance` print one line",
            "  per entity; `--sheet` draws its construction and `--describe` explains",
            "  the sound; `show all` composes the complete inventory;",
            "* **exit codes** — 0 done; 1 the file was read and the answer is",
            "  \"none\" (no voice, no performance, no record of the kind asked for), or",
            "  its content is malformed; 2 the command line was wrong — an unknown",
            "  verb or option, a value out of range, options that cannot combine, or a",
            "  path that does not exist;",
            "* **stdout and stderr** — the report on stdout, the mistakes on stderr;",
            "* **the map** — `help map` prints the shape of the whole command line,",
            "  the six groups with every verb and every kind, one line each; it is read",
            "  from the parser, and the pages carry what a map cannot: the options;",
            "* **the generated documents** — `docs cli`, `docs algorithms` and",
            "  `docs tuning` print a Markdown reference to stdout; redirect it to the",
            "  documented path to regenerate that file, and `docs check` says which of",
            "  the three is not what its command prints. They are the maintainer's",
            "  commands: the musician's verbs print no markdown.",
            "",
            "## The commands, as the parser prints them",
            "",
        ]
    )
    for action in parser._actions:
        if not isinstance(action, argparse._SubParsersAction):
            continue
        for name, sub in action.choices.items():
            if sub.prog.split()[-1] != name:  # argparse lists an alias by itself
                continue
            _markdown_page(lines, sub, f"dxconvey {name}", depth=3)
    return "\n".join(lines) + "\n"


def _reference_help(parser: argparse.ArgumentParser) -> str:
    """Render a fixed 80-column terminal page without changing interactive help."""
    class ReferenceFormatter(parser.formatter_class):
        def __init__(self, prog):
            super().__init__(prog=prog, width=78)  # argparse reserves two columns

        def add_argument(self, action):
            super().add_argument(action)
            # Older argparse measures subcommands at their parent's indentation.
            if isinstance(action, argparse._SubParsersAction) and action.help is not argparse.SUPPRESS:
                for child in self._iter_indented_subactions(action):
                    size = self._current_indent + len(self._format_action_invocation(child))
                    self._action_max_length = max(self._action_max_length, size)

        def _format_action_invocation(self, action):
            # Print the value once for a pair of aliases on every Python version.
            if len(action.option_strings) > 1 and action.nargs != 0:
                default = self._get_default_metavar_for_optional(action)
                return ", ".join(action.option_strings) + " " + self._format_args(action, default)
            return super()._format_action_invocation(action)

    page = copy.copy(parser)
    page.formatter_class = ReferenceFormatter
    page.color = False
    return page.format_help()


def _markdown_page(
    lines: list[str], parser: argparse.ArgumentParser, title: str, depth: int
) -> None:
    """One page of the reference, and the pages of its own subcommands.

    The kinds of ``show`` are subcommands too, and their flags are the ones a
    reader looks for: the reference carries them, so the document and the help
    stay one object at every level.
    """
    text = "\n".join(line.rstrip() for line in _reference_help(parser).splitlines())
    lines.extend([f"{'#' * depth} `{title}`", "", "```", text, "```", ""])
    nested = _subparsers(parser)
    if nested is None:
        return
    for name, sub in nested.choices.items():
        if sub.prog.split()[-1] != name:
            continue
        _markdown_page(lines, sub, f"{title} {name}", depth + 1)


def _subparsers(parser: argparse.ArgumentParser):
    """The subcommand table of a parser, or ``None``."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action
    return None


def _command_names(parser: argparse.ArgumentParser) -> set[str]:
    """The commands the parser knows: the choices of its subparser, not a copy."""
    table = _subparsers(parser)
    return set(table.choices) if table is not None else set()


def _command_parser(parser: argparse.ArgumentParser, *names: str):
    """The page of a command path — `show voice` is the page of that kind.

    ``None`` when the path does not exist, and with it the word that failed, the
    page that word was read against, and the words that did resolve: the refusal
    names the word and the page that lists its neighbours.
    """
    node = parser
    for index, name in enumerate(names):
        table = _subparsers(node)
        if table is None:
            return None, name, node, list(names[:index])
        child = table.choices.get(name)
        if child is None:
            return None, name, node, list(names[:index])
        node = child
    return (None if node is parser else node), None, None, list(names)


def _generated_document(name: str, counted: list[Bundle]) -> str:
    """One generated document, from the code that knows it: the text, not printed.

    The one place a document is produced: `docs` prints what this returns and
    `docs check` compares a file with it, so the two cannot disagree about what a
    document is.
    """
    if name == "cli":
        return cli_markdown_document(build_parser())
    if name == "algorithms":
        return algorithms.markdown_document(
            algorithm_usage(counted) if counted else None
        )
    return microtuning.markdown_document(counted or None)


def _is_current(found: str, generated: str, counted: list[Bundle]) -> bool:
    """Is ``found`` what the generator prints, or its public build with no dumps?

    Stripping a counted row leaves a blank line that a document generated without
    dumps never had, so the public comparison does not count repeated blank lines.
    """
    if found == generated:
        return True
    squeeze = functools.partial(re.sub, r"\n{3,}", "\n\n")
    return not counted and squeeze(found) == squeeze(strip_private(generated))


#: The three states of `docs check`, and the words the rows print
_UP_TO_DATE = "up to date"
_STALE = "stale"
_NOT_FOUND = "not found"


def _check_documents(quiet: bool = False) -> int:
    """The three generated files against what their commands print, now.

    The paths are the ones `_DOCUMENTS` declares, read where this package lives, and
    the statistics are those of the checkout's reference dumps, so the answer does not
    depend on the directory the command is run from.  A checkout that names none
    compares each file with the public build of the generated text, the private marks
    stripped, which is what a published copy holds.  Exit 1 is the answer "no": at least
    one file is not what its command prints, or is not there at all.
    """
    counted = _dumps_or_the_repository([]) or []
    rows: list[tuple[str, str, str]] = []
    for name, _text, _page, path in _DOCUMENTS:
        target = _ROOT / path
        if not target.exists():
            state = _NOT_FOUND
        elif _is_current(target.read_text(encoding="utf-8"),
                         _generated_document(name, counted), counted):
            state = _UP_TO_DATE
        else:
            state = _STALE
        rows.append((path, f"dxconvey docs {name}", state))

    width_path = max(len("file"), *(len(path) for path, _c, _s in rows))
    width_command = max(len("command"), *(len(c) for _p, c, _s in rows))
    width_state = max(len(state) for _p, _c, state in rows)
    lines: list[str] = []
    if not quiet:
        lines.append(
            f"  {'file':<{width_path}}  {'command':<{width_command}}  state"
        )
        lines.append(
            f"  {'-' * width_path}  {'-' * width_command}  {'-' * width_state}"
        )
    for path, command, state in rows:
        lines.append(f"  {path:<{width_path}}  {command:<{width_command}}  {state}")
    if not quiet:
        lines.append("")
        lines.extend(
            textwrap.wrap(
                "up to date: the file is what its command prints.  stale: it is "
                "not — run the command beside it and redirect it over the path, "
                "and commit the file in the same change.  not found: the path is "
                "not in the checkout this package lives in.",
                REPORT_WIDTH - 2,
                initial_indent="  ",
                subsequent_indent="  ",
            )
        )
    print("\n".join(lines))
    return 0 if all(state == _UP_TO_DATE for _p, _c, state in rows) else 1


def cmd_docs(args: argparse.Namespace) -> int:
    """One generated document, from the code that knows it."""
    if args.document == "check":
        return _check_documents(quiet=args.quiet)
    if args.document == "cli":
        print(_generated_document("cli", []), end="")
        return 0
    counted = _dumps_or_the_repository(args.source)
    if counted is None:
        return 2
    print(_generated_document(args.document, counted), end="")
    return 0


#: The word that asks for the map of the command line instead of a page: `help`
#: prints one page of the reference, `help map` prints the shape of all of them.
_MAP_WORD = "map"


def _synopsis(parser: argparse.ArgumentParser) -> str:
    """The positionals of a page as the usage block would print them."""
    out = []
    for action in parser._actions:
        if action.option_strings or isinstance(action, argparse._SubParsersAction):
            continue
        name = action.metavar or action.dest.upper()
        out.append(f"<{name}>" + ("..." if action.nargs in ("+", "*") else ""))
    return " ".join(out)


#: The verbs whose kinds are a **word** and not a table of subparsers, with the
#: declaration their page prints.  `convert` is the one today: it takes one file at a
#: time, so its answers are a `words` positional (`nargs="*"`, no `choices` — the
#: parser cannot tell a kind from a file name there) and the map, which walks
#: subparsers, read it as a leaf and lost four answers from the one page that lists
#: them all.  A second verb of that shape adds one line here.
WORD_KINDS: dict[str, dict[str, str]] = {"convert": CONVERT_KIND_LINES}


def _positional_kinds(verb: str) -> list[tuple[str, str]]:
    """The kinds a verb declares as words: ``[(name, one-line help), …]``.

    Read from `WORD_KINDS`, which is the same declaration the verb's own page prints,
    so a kind cannot be in the map and missing from `-h`, or the other way round.
    """
    declared = WORD_KINDS.get(verb, {})
    return list(declared.items())


def _short_help(table: argparse._SubParsersAction) -> dict[str, str]:
    """The one-line help of each kind, which `add_parser` keeps beside the parser.

    ``argparse`` stores the ``help`` of a subcommand in the pseudo action of the
    parent, not on the child parser: read from there, the map says what `-h` says.
    """
    return {
        pseudo.dest: " ".join(pseudo.help.split())
        for pseudo in table._choices_actions
        if pseudo.help
    }


def _map_tree_rows(
    table: argparse._SubParsersAction, prefix: str = ""
) -> list[tuple[str, str]]:
    """The rows of the tree: a branch and the one-line help of every verb and kind.

    A pseudo action without a one-line help is a **group** — the four of them are the
    sections the plain map separates with blank lines — so a group is a heading at the
    root and its verbs hang under it.  The order is the parser's, the one `-h` prints.
    """
    texts = _short_help(table)
    groups: list[tuple[str, list[str]]] = []
    for pseudo in table._choices_actions:
        if pseudo.help:
            # the first verb of a table with no heading: the root of a verb's kinds
            if not groups:
                groups.append(("", []))
            groups[-1][1].append(pseudo.dest)
        else:
            groups.append((pseudo.dest, []))
    rows: list[tuple[str, str]] = []
    for title, names in groups:
        if title:
            rows.append((title, ""))
        for index, name in enumerate(names):
            last = index == len(names) - 1
            rows.append((prefix + ("└─ " if last else "├─ ") + name, texts[name]))
            deeper = _subparsers(table.choices[name])
            if deeper is not None:
                rows.extend(_map_tree_rows(deeper, prefix + ("   " if last else "│  ")))
                continue
            # the kinds a verb declares as a word hang under it like the others
            kinds = _positional_kinds(name)
            below = prefix + ("   " if last else "│  ")
            for index_kind, (kind, text) in enumerate(kinds):
                branch = "└─ " if index_kind == len(kinds) - 1 else "├─ "
                rows.append((below + branch + kind, text))
    return rows


def _map_tree(parser: argparse.ArgumentParser, head: list[str]) -> str:
    """The map drawn with its branches: the same answer, the shape instead of a list.

    Read from the parser like the plain map, so neither rendering can name a command
    the other does not have.  What the tree gives up is the **full path on every
    line**: here the path is the branches above it, so a line found while scrolling
    does not say what it is, and `grep` cannot find one.  That is why it is an option
    of `help map` and the plain map is the default.
    """
    root = _subparsers(parser)
    if root is None:
        return "\n".join(head)
    rows = _map_tree_rows(root)
    # the column of the help is the deepest branch, not the longest line: the group
    # headings are full sentences and would push every row half a page to the right
    pad = max(len(branch) for branch, text in rows if text) + 2
    lines = list(head)
    for branch, text in rows:
        if not text:
            lines.extend(["", branch])
            continue
        lines.extend(
            textwrap.wrap(
                text,
                REPORT_WIDTH,
                initial_indent=f"{branch:<{pad}}",
                subsequent_indent=" " * pad,
            )
        )
    return "\n".join(line.rstrip() for line in lines)


def cli_map(parser: argparse.ArgumentParser, tree: bool = False) -> str:
    """The map of the command line: the six groups, the verbs and every kind.

    It is the shape a reader keeps in their head — a dump, the instrument, the output,
    the reference — and it is **read from the parser**, so a verb that moves cannot
    leave the map behind.  One line per kind, the same line `dxconvey VERB -h` lists:
    the map says which answer exists, the page says what it takes.  With ``tree`` the
    same map is drawn with its branches (`--tree`), which reads as a shape and not as
    a list, and gives up the full path on every line.
    """
    lines = [
        "the map of the command line",
        "",
        "A verb says what you want, a kind says which answer, and the options come after",
        "both.  `dxconvey VERB -h` is the page of a verb, `dxconvey VERB KIND -h` the",
        "page of a kind, and `dxconvey help VERB KIND` prints the same one.",
    ]
    if tree:
        # the same map, drawn: the head is the same, the rows are the branches
        return _map_tree(parser, lines)

    def entry(indent: str, label: str, text: str) -> list[str]:
        head = f"{indent}{label}"
        if not text:
            return [head]
        prefix = f"{head}  ·  "
        return textwrap.wrap(
            text,
            REPORT_WIDTH,
            initial_indent=prefix,
            subsequent_indent=" " * len(prefix),
        )

    table = _subparsers(parser)
    if table is None:
        return "\n".join(lines)
    for pseudo in table._choices_actions:
        if not pseudo.help:  # the title of a group
            lines.append("")
            lines.append(pseudo.dest)
            continue
        verb = table.choices[pseudo.dest]
        lines.extend(entry("  ", pseudo.dest, " ".join(pseudo.help.split())))
        nested = _subparsers(verb)
        if nested is None:
            for kind, text in _positional_kinds(pseudo.dest):
                lines.extend(entry("    ", f"{pseudo.dest} {kind}", text))
            continue
        texts = _short_help(nested)
        for pseudo_kind in nested._choices_actions:
            if not pseudo_kind.help:
                continue
            child = nested.choices[pseudo_kind.dest]
            label = f"{pseudo.dest} {pseudo_kind.dest} {_synopsis(child)}".strip()
            lines.extend(entry("    ", label, texts[pseudo_kind.dest]))
            deeper = _subparsers(child)
            if deeper is None:
                continue
            deep_texts = _short_help(deeper)
            for pseudo_deep in deeper._choices_actions:
                if not pseudo_deep.help:
                    continue
                grand = deeper.choices[pseudo_deep.dest]
                label = (
                    f"{pseudo.dest} {pseudo_kind.dest} {pseudo_deep.dest} "
                    f"{_synopsis(grand)}"
                ).strip()
                lines.extend(entry("      ", label, deep_texts[pseudo_deep.dest]))
    return "\n".join(line.rstrip() for line in lines)


def cmd_about(args: argparse.Namespace) -> int:
    """The tool's own page: the version, the two addresses, the author."""
    print("\n".join(about_module.render(quiet=args.quiet)), end="\n")
    return 0


def cmd_help(args: argparse.Namespace) -> int:
    parser = build_parser()
    # no word at all is the whole page, which the last line prints; `""` is a word
    # that names nothing, and it is refused with the list.  The empty list is what
    # `nargs="*"` gives for no words — not `None` — and it is a defect to read it as
    # a word: a bare verb answers
    if args.topic == [_MAP_WORD]:
        print(cli_map(parser, tree=args.tree))
        return 0
    if args.tree:
        _refuse("--tree draws the map of the command line: it is an option of "
            "`dxconvey help map`")
        return 2
    if args.topic:
        command, bad, parent, walked = _command_parser(parser, *args.topic)
        if command is None and bad is not None and walked:
            table = _subparsers(parent) if parent is not None else None
            if table is None:
                # the words after this command are its values, not its kinds —
                # `convert banks -h` is the page of `convert`, and so is this
                command = parent
            else:
                # a kind is a page: the page lists them, and the refusal says which
                # page it is
                words = " ".join(walked)
                _refuse(f"{_diagnostic_token(bad)} is not a kind of `{words}`"
                    "\n  the kinds are: "
                    + ", ".join(table.choices)
                    + f"\n  and `dxconvey {words} -h` is the page")
                return 2
        if command is None:
            named = " ".join(args.topic) if args.topic else ""
            table = _subparsers(parser)
            # the parser's order, the same list and the same order the front door
            # gives when a word is neither a command nor a file
            ordered = list(table.choices) if table is not None else []
            shown = _diagnostic_token(named, "  ")
            _refuse(f"no command {shown}"
                "\n  the commands are: " + ", ".join(ordered))
            return 2
        print(command.format_help(), end="")
        return 0
    print(parser.format_help(), end="")
    return 0


#: the verbs whose second word is a kind, the kinds in the order the help lists
#: them, and the kind a bare verb means.  A kind that has kinds of its own —
#: `instrument lfo`, `instrument tuning` — is completed in `_default_kind` too.
_KINDS = {
    "show": tuple(_KIND_HELP),
    "instrument": tuple(_INSTRUMENT_KIND_HELP),
    "docs": ("cli", "algorithms", "tuning", "check"),
    "recipe": tuple(recipe_module.TARGETS),
}
_DEFAULT_KIND = {
    "show": "summary", "instrument": "memory", "docs": "cli", "recipe": "dexed",
}

#: the kinds that are menus themselves: path -> (kinds, the one a bare word means)
_NESTED_KINDS = {
    ("instrument", "tuning"): (("presets", "voice"), "presets"),
    ("instrument", "lfo"): (("waves", "rates", "ramps", "voice"), "waves"),
}

#: the verbs that moved under `instrument`, and where they went: a word that used
#: to be a verb is answered with its new command, not with the list of commands
_MOVED = {
    "anatomy": "instrument memory",
    **{
        name: f"instrument {name}"
        for name in ("algorithm", "tuning", "envelope", "scaling", "lfo")
    },
}


def _numbers_like(token: str) -> bool:
    """``5`` or ``1,3,5``: the preset numbers of `tuning`, which needs no kind word."""
    return bool(token) and all(
        chunk.isdigit() for chunk in token.split(",") if chunk
    ) and not token.endswith(",")


#: the verbs whose first option may not come before the kind, and the shape to copy
_KIND_FIRST = {"convert": "banks FILE", "instrument": "envelope", "recipe": "dexed FILE"}


def _takers(verb: str, option: str) -> list[str]:
    """The kinds of ``verb`` whose page declares ``option``, as full command paths.

    Read from `_option_owners`, the map `main` builds from the parser before any word
    is refused, so the sentence that names the kind that takes the option cannot age:
    an option that moves from one kind to another moves here too.  The option
    of the command line itself (`-q`) has `dxconvey` as its only owner and no kind.
    """
    return [
        path
        for path in getattr(_Parser, "owners", {}).get(option, [])
        if path.split()[:1] == [verb]
    ]


def _kind_first(argv: list[str]) -> str | None:
    """The sentence for an option written before the kind, or None.

    The options of a verb go after its kind.  `show` enforces it, and this closes the
    same case for `convert`, which would otherwise accept `convert -o OUT banks FILE`.
    """
    if not argv or argv[0] not in _KIND_FIRST:
        return None
    if len(argv) < 2 or not argv[1].startswith("-"):
        return None
    if argv[1] in ("-h", "--help", "--version"):
        return None
    if argv[1] in ("-q", "--quiet"):
        # the one global option: it has its own sentence, `-q comes before the verb`
        return None
    return (
        f"{argv[1]} is an option of a kind, and the options of a kind go after it: "
        f"write `{argv[0]} {_KIND_FIRST[argv[0]]} {argv[1]} ...`"
    )


#: the kinds whose default can be omitted even when a number follows: `tuning 1`
#: is `tuning presets 1`, because the numbers are the subject of `presets`
_NUMBER_DEFAULT = {("instrument", "tuning")}


def _complete(argv: list[str]) -> list[str] | None:
    """The kind a menu of kinds means, and the mistakes of a written one.

    ``instrument lfo`` is ``instrument lfo waves`` and ``instrument tuning`` is
    ``instrument tuning presets``; an option written before the nested kind is
    refused by name, and a word that is not one of its kinds is answered with
    those that are.
    """
    for length in (2, 3):
        path = tuple(argv[:length])
        nested = _NESTED_KINDS.get(path)
        if nested is None:
            continue
        kinds, default = nested
        rest = argv[length:]
        if not rest:
            return argv + [default]
        word = rest[0]
        if word in kinds or word in ("-h", "--help"):
            return argv
        if word in ("-q", "--quiet"):
            # the one global option has its own sentence, and its own place
            tail = argv[:length] + rest[1:]
            _refuse(f"{word} comes before the verb\n"
                f"  {' '.join(['dxconvey', word, *tail])}")
            return None
        if word.startswith("-"):
            _refuse(f"{word} is an option of a kind, and the options of a kind "
                f"go after it: write `{' '.join(path)} {default} {word} ...`")
            return None
        if path in _NUMBER_DEFAULT and _numbers_like(word):
            return argv[:length] + [default] + rest
        _refuse(f"{_diagnostic_token(word)} is not a kind of `{' '.join(path)}`\n"
            "  the kinds are: " + ", ".join(kinds))
        return None
    return argv


def _default_kind(argv: list[str]) -> list[str] | None:
    """The kind a verb means when it is not written; ``None`` is a mistake.

    ``show FILE`` is ``show summary FILE``, ``instrument`` is ``instrument
    memory``, ``instrument lfo`` is ``instrument lfo waves``.  The options of a
    kind come after the kind, so an option written before it is refused by name
    instead of being guessed at.  A bare verb is completed with its default kind,
    because a verb must answer with no options at all.
    """
    if not argv or argv[0] not in _KINDS:
        return argv
    verb, kinds = argv[0], _KINDS[argv[0]]
    default = _DEFAULT_KIND.get(verb)
    if len(argv) == 1:
        return _complete(argv + [default]) if default else argv
    first = argv[1]
    if first in ("-h", "--help"):
        return argv
    if first == "--":
        return _complete(argv[:1] + [default] + argv[1:]) if default else argv
    if first.startswith("-"):
        if not default:
            # the verb has no kind to complete, so the option is the mistake and
            # argparse reports it: nothing to answer with here
            return argv
        if first in ("-q", "--quiet"):
            # `_kind_first` leaves this one to us for `show`, `docs` and
            # `instrument`: `-q` is the command line's own option, and the sentence
            # says where it goes instead of writing a command that the tool refuses
            tail = argv[:1] + argv[2:]
            _refuse(f"{first} comes before the verb\n"
                f"  {' '.join(['dxconvey', first, *tail])}")
            return None
        takers = _takers(verb, first)
        # the kind the reader wrote does not have to be the first word after the
        # option: an option takes its value, and the kind may follow it
        written = next(
            (
                word
                for word in argv[2:]
                if not word.startswith("-")
                and any(path.split()[-1] == word for path in takers)
            ),
            None,
        )
        if written is not None:
            path = next(path for path in takers if path.split()[-1] == written)
            _refuse(f"{first} is an option of a kind, and the options of a kind "
                f"go after it: write `{path} {first} ...`")
            return None
        if f"{verb} {default}" in takers:
            _refuse(f"{first} is an option of a kind, and the options of a kind "
                f"go after it: write `{verb} {default} {first} ...`")
            return None
        if takers:
            # the option belongs to another kind of this verb: name the kinds that
            # take it, and say it is not the default's — the suggestion the default
            # would give is a command the tool then refuses
            named = ", ".join(f"`{path}`" for path in takers)
            _refuse(f"{first} is an option of {named}, not of `{verb} {default}`"
                f"\n  write `{takers[0]} {first} ...`")
            return None
        _refuse(f"{first} is not an option of `{verb}`"
            f"\n  `dxconvey {verb} -h` lists its kinds, and the page of a kind "
            "lists the options it takes")
        return None
    if first in kinds:
        return _complete(argv)
    if verb in ("show", "recipe"):
        if not Path(first).exists():
            _refuse(f"{_diagnostic_token(first)} is neither a kind of `{verb}` nor a file that "
                "exists\n  the kinds are: " + ", ".join(kinds))
            return None
        return _complete(argv[:1] + [default] + argv[1:])
    _refuse(f"{_diagnostic_token(first)} is not a kind of `{verb}`\n  the kinds are: "
        + ", ".join(kinds))
    return None


def main(argv: list[str] | None = None) -> int:
    # Pipes and files carry UTF-8 even when Windows defaults to a legacy code page.
    # Leave terminals and streams supplied by embedding callers alone.
    if argv is None:
        for stream, original in ((sys.stdout, sys.__stdout__), (sys.stderr, sys.__stderr__)):
            if stream is not None and stream is original and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors=stream.errors)
    argv = list(sys.argv[1:] if argv is None else argv)

    # A path in the first position means `show`: `dxconvey FILE.syx`.  A word
    # that is neither a command nor a file is answered by naming both readings,
    # because that is what a mistyped verb and a mistyped file name look like.
    # The set is the parser's own choices, not a copy that can fall behind.
    # The one global option that takes no value may come before the verb.
    parser = build_parser()
    _Parser.owners = _option_owners(parser)
    _Parser.paths = _command_paths(parser)
    _Parser.top = parser
    commands = _command_names(parser)
    head = 0
    while head < len(argv) and argv[head] in ("-q", "--quiet"):
        head += 1
    leading, rest = argv[:head], argv[head:]
    if rest and rest[0] not in commands and not rest[0].startswith("-"):
        if Path(rest[0]).exists():
            rest.insert(0, "show")
        else:
            moved = _MOVED.get(rest[0])
            hint = (
                f"\n  {rest[0]} describes the instrument: write "
                f"`{' '.join(['dxconvey', moved, *rest[1:]])}`"
                if moved is not None
                else ""
            )
            table = _subparsers(parser)
            ordered = list(table.choices) if table is not None else sorted(commands)
            _refuse(
                f"'{rest[0]}' is neither a command nor a file that exists{hint}"
                "\n  the commands are: " + ", ".join(ordered)
            )
            return 2
    elif rest[:1] == ["--"] and len(rest) > 1:
        # `dxconvey -- FILE.syx`: the end of the options is where a file named
        # like an option would start, and the convenience still applies.  Here
        # the reading is not ambiguous, so a missing file is named as such.
        if not Path(rest[1]).exists():
            _refuse(f"no such file or directory: {rest[1]}")
            return 2
        rest = ["show"] + rest

    refused = _kind_first(rest)
    if refused is not None:
        _refuse(refused)
        return 2
    rest = _default_kind(rest)
    if rest is None:
        return 2
    argv = leading + rest

    _Parser.argv = argv
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help(sys.stderr)
        return 2
    try:
        code = args.func(args)
        # the flush belongs inside the try: a small report still sits in the
        # buffer here, and the interpreter's own flush at shutdown would be the
        # one to meet the closed pipe and print "Exception ignored in ...".
        sys.stdout.flush()
        return code
    except BrokenPipeError:
        # `| head` closed the pipe: not a mistake, and nothing left to say.  The
        # process ends here, so the interpreter does not flush again.
        os._exit(0)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
