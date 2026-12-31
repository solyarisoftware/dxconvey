"""The public build of a document: the private marks, replaced by what they promise.

One implementation, because the build script and the boundary tests must agree: a second
copy of this regular expression is a second definition of what "private" means.  The
policy — which documents are published, which words may not travel, the three authorised
links — lives in the tests, which are the repository's rule; this module is only the
mechanism.
"""

from __future__ import annotations

import re

#: the blocks: `<!-- private -->…<!-- /private -->`, and the form with the sentence
#: that replaces them, `<!-- private: a sentence instead. -->…<!-- /private -->`
PRIVATE_BLOCK = re.compile(
    r"<!--\s*private(?P<sub>:\s*(?P<text>.*?))?\s*-->.*?<!--\s*/private\s*-->", re.S
)


def strip_private(text: str) -> str:
    """The public build of a document: the marks are replaced by what they promise.

    A mark with a substitution (`<!-- private: a sentence instead. -->`) leaves that
    sentence behind, so the prose keeps reading; a bare mark leaves nothing.
    """
    return PRIVATE_BLOCK.sub(lambda m: (m.group("text") or "").strip(), text)


def mark_fragments(text: str) -> list[str]:
    """What a strip would leave behind if a mark were broken or nested.

    A half-open mark survives `strip_private()` as a literal comment, which renders as
    nothing and reads as a deleted paragraph with no way to tell: the build refuses a
    document whose text still carries the word after the strip.
    """
    return [line for line in text.splitlines() if "private" in line and "<!--" in line]
