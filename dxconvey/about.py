"""The tool's own page: who wrote it, where it lives, how to support it.

`dxconvey about` answers one question — *what is this program, and where do I find
it?* — and it answers with rows, because every line here is a value a reader may
want to copy: the two addresses and the donation link.  The number it
prints is `dxconvey.__version__`, the same one `--version` prints, so the page and
the flag cannot say different things — and beside it the date, written in the same
module: `version` and `date` are one fact in two halves, the day this number was
written.  While the version is unpublished that is the day of the tree; on the day
it is published, including as 0.x, the same row is the date of that release.

What the page deliberately does **not** carry: the licence.  The file `LICENSE` says
it, and a second copy on this page could only disagree with it.

`state` combines explicit publication status with the number's compatibility promise:
0.x may still change even when published; from 1.0.0 a minor keeps the command line.
Publishing 0.1 does not automatically make the version 1.0.0.  The policy is
`docs/tool/versioning.md`.
"""

from __future__ import annotations

import textwrap

from . import __date__, __released__, __version__
from .text import REPORT_WIDTH

#: Who, and where.  One constant per fact, so a test can name the fact it checks
#: and the site can change in one place.
AUTHOR = "Giorgio Robino"
HOME = "https://solyaris.altervista.org/dxconvey.html"
SOURCE = "https://github.com/solyarisoftware/dxconvey"
SUPPORT = "https://www.paypal.com/donate/?hosted_button_id=AEV3EVJEUFM32"

#: What the tool is, in the words of the command line's own front page.
WHAT = "read a DX7II SysEx dump, report what it holds, and convert it to DX7 banks"


def state(version: str = __version__, *, released: bool = __released__) -> str:
    """Publication is explicit; compatibility is the number's separate promise."""
    publication = "released" if released else "in development and unreleased"
    major = version.split(".", 1)[0]
    promise = (
        "on a 0.x line the command line may change"
        if major.isdigit() and int(major) == 0
        else "a minor version keeps the command line it promises"
    )
    return f"{publication}: {promise}"


def rows(
    version: str = __version__, date: str = __date__, *, released: bool = __released__,
) -> list[tuple[str, str]]:
    """The page as ``label, value``: one row per fact, in the order it is read.

    `date` sits beside `version` because the two are one fact in two halves: the day
    this number was written while unpublished, or its release date once published.
    A public 0.x is a release without a 1.x stability promise.

    There is **no inbox** on the page, and the absence is a decision: the channel of a
    program is the tracker of its repository — the `source` row, where a question about
    the tool is answered in public and stays searchable — while an e-mail address in a
    command run a hundred times a day would be an invitation to spam with nothing to
    gain.
    """
    return [
        ("version", version),
        ("date", date),
        ("what", WHAT),
        ("state", state(version, released=released)),
        ("author", AUTHOR),
        ("home", HOME),
        ("source", SOURCE),
        ("support", SUPPORT),
    ]


def render(quiet: bool = False, width: int = REPORT_WIDTH) -> list[str]:
    """The page, aligned, wrapped at ``width``; ``quiet`` changes nothing.

    `-q` is *one row per item instead of the sheet*, and this answer is already one
    row per item: there is no sheet around it to leave out, which is what the `-q`
    of the command line says of the verbs whose output is rows already.
    """
    page = rows()
    column = max(len(label) for label, _ in page) + 2
    lines: list[str] = []
    for label, value in page:
        # a value never breaks inside itself: an address split over two lines is
        # an address that cannot be copied, so `break_long_words` stays off
        wrapped = textwrap.wrap(
            value,
            width=max(width - column, 20),
            break_long_words=False,
            break_on_hyphens=False,
        ) or [""]
        lines.append(f"{label:<{column}}{wrapped[0]}")
        lines.extend(" " * column + rest for rest in wrapped[1:])
    return lines
