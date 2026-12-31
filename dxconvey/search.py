"""The query: which voices of a set of dumps answer a question.

`show voice` filters one dump — `--type`, `--name`, `--slot` — and `show counts` reads a
list and answers *how many*.  Neither answers *where*: a musician asking *"which of my
fifteen banks has a bowed string that swells, and in which slot"* had to run fifteen
commands.  This module is that answer, and it is a **verb** (`search`) and not a kind of
`show`, because its subject is not a dump: it is a set of dumps and a query.

Three criteria, and every one of them is a **word of the closed vocabulary the sheets
already print** — the taxonomy's seventeen tags and eight categories (`CATEGORIES`), and
the fourteen behaviour axes with their words (`AXES`).  That is the whole design: a filter
whose words are data cannot describe a voice differently from the sheet that describes it,
and there is no query language to learn, to test and to keep compatible.  A word that is
not in the vocabulary is refused at the edge with the list of what the axes say, and the
repetitions of a criterion are an **AND**.

The answer is one row per hit — the file, the slot, the name, the tag, the algorithm —
because a search says *where a thing is*, and the voice it names is one command away
(`show voice FILE --slot N`).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import algorithms, taxonomy
from .bundle import Bundle
from .text import REPORT_WIDTH

#: The words `--sound` takes: every word of the fourteen axes, with the axes that use it.
#: A word can belong to more than one axis — `static` is a `lfo_motion` and a `timbre`,
#: `single` is a `density` and a `layering` — and a hit in either is a hit: the criteria
#: are the reader's, not the table's.
SOUND_WORDS: dict[str, tuple[str, ...]] = {}
for _axis in taxonomy.AXES:
    for _word, _rule in _axis.words:
        SOUND_WORDS.setdefault(_word, ())
        if _axis.name not in SOUND_WORDS[_word]:
            SOUND_WORDS[_word] = (*SOUND_WORDS[_word], _axis.name)
del _axis, _word, _rule


@dataclass(frozen=True)
class Criteria:
    """What the query asks: tags or categories, a name, and words of the axes."""

    tags: frozenset[str] = frozenset()
    name: str | None = None
    sounds: tuple[str, ...] = ()
    #: the words as the reader typed them, for the sentence of an empty answer
    asked: tuple[str, ...] = ()

    def says(self) -> str:
        """The criteria as one clause, for the sentence of an empty answer."""
        parts = []
        if self.tags:
            parts.append("--type " + ", ".join(sorted(self.tags)))
        if self.name:
            parts.append(f"--name {self.name!r}")
        if self.sounds:
            parts.append("--sound " + ", ".join(self.sounds))
        return " · ".join(parts)


def make(type_words: tuple[str, ...] = (), name: str | None = None,
         sound_words: tuple[str, ...] = ()) -> Criteria:
    """Build the criteria from the words of the command line, or say which word is wrong.

    `--type` is read through `taxonomy.tags_of`, so a tag and a category select the same
    way they do in `show voice`; `--sound` is checked against `SOUND_WORDS`, the words of
    the fourteen axes that `instrument behaviour` prints.  A word outside either
    vocabulary is a mistake in the command line, and the caller says it with exit 2.
    """
    tags: set[str] = set()
    for word in type_words:
        found = taxonomy.tags_of(word)
        if not found:
            raise ValueError(
                f"no sound type {word.strip().lower()!r}: `--type` takes one of the "
                "seventeen tags or one of the eight categories (`dxconvey instrument "
                "sound-type` prints both)"
            )
        tags |= found
    sounds: list[str] = []
    for word in sound_words:
        folded = word.strip().lower()
        if folded not in SOUND_WORDS:
            raise ValueError(
                f"no behaviour word {word.strip().lower()!r}: `--sound` takes the words "
                "of the fourteen axes (`dxconvey instrument behaviour` prints them)"
            )
        if folded not in sounds:
            sounds.append(folded)
    asked = tuple(word.strip() for word in type_words) + (
        (name,) if name else ()
    ) + tuple(sound_words)
    return Criteria(frozenset(tags), name, tuple(sounds), asked)


def value(behaviour: taxonomy.Behaviour, axis_name: str) -> str | frozenset[str]:
    """One axis of a behaviour: the word, or the set of tags for ``touch``."""
    return getattr(behaviour, axis_name)


def matches(behaviour: taxonomy.Behaviour | None, criteria: Criteria) -> bool:
    """Whether one voice answers every criterion, in the closed vocabulary."""
    if behaviour is None:
        return not criteria.sounds
    for word in criteria.sounds:
        axes = SOUND_WORDS[word]
        if not any(
            (word in value(behaviour, axis))
            if isinstance(value(behaviour, axis), frozenset)
            else value(behaviour, axis) == word
            for axis in axes
        ):
            return False
    return True


@dataclass(frozen=True)
class Hit:
    """One voice of one dump: where it is, and what the row says about it."""

    bundle: Bundle
    slot: str
    name: str
    tag: str | None
    algorithm: int


def hits(bundles: list[Bundle], criteria: Criteria) -> list[Hit]:
    """Every voice of these dumps that answers the query, in file order and then by slot.

    The tag of a voice is the one its row prints (`taxonomy.imitate`, the same call the
    sheet makes), so `--type` here and `--type` in `show voice` select the same voices.
    A factory slot holds no voice of its own and has no tag: it is never a hit, and it is
    not counted among the voices looked at either — the question is about sounds.
    """
    found: list[Hit] = []
    for bundle in bundles:
        for voice in bundle.voices:
            if bundle.is_factory_slot(voice):
                continue
            alg = algorithms.by_number(voice.algorithm + 1)
            guess = taxonomy.imitate(
                voice, alg, voice.name, supplement=bundle.supplement_for(voice)
            )
            # A non-init supplement can leave factory voice bytes outside factory slots.
            if guess.tag is None and guess.behaviour is not None:
                continue
            if criteria.tags and guess.tag not in criteria.tags:
                continue
            if criteria.name and criteria.name.lower() not in voice.name.lower():
                continue
            if not matches(guess.behaviour, criteria):
                continue
            found.append(
                Hit(bundle, voice.slot_label, voice.name, guess.tag, alg.number)
            )
    return found


def _file_labels(found: list[Hit]) -> dict[Path, str]:
    """Keep basenames unless matching files need parent directories to tell them apart."""
    groups: dict[str, set[Path]] = {}
    for hit in found:
        path = hit.bundle.path
        groups.setdefault(path.name, set()).add(path)
    labels = {}
    for paths in groups.values():
        for depth in range(1, max(len(path.parts) for path in paths) + 1):
            candidates = {path: str(Path(*path.parts[-depth:])) for path in paths}
            if len(set(candidates.values())) == len(paths):
                labels.update(candidates)
                break
    return labels


def render(found: list[Hit], quiet: bool = False, width: int = REPORT_WIDTH) -> list[str]:
    """The rows of a search: the file, the slot, the name, the tag, the algorithm.

    The file column is as wide as the longest name in the answer — a search over fifteen
    banks prints the file fifteen times, and a column that moves every row would make the
    answer unreadable.  The rest is the row `-q show voice` prints, less what a search
    does not ask (the carriers and the portability of the conversion are questions about
    one voice, and the reader has the command for them in the row itself).
    """
    if not found:
        return []
    # one column, as wide as the longest file name of the answer: cutting a path would
    # cut the thing the reader has to type, and a name of sixty columns is not a file
    labels = _file_labels(found)
    file_width = max(map(len, labels.values()))
    rows = []
    for hit in found:
        rows.append(
            f"{labels[hit.bundle.path]:<{file_width}}  {hit.slot:>3}  {hit.name:<16} "
            f"{hit.tag or '-':<11} alg {hit.algorithm:>2}"
        )
    if quiet:
        return rows
    dumps = len(labels)
    words = "voice" if len(found) == 1 else "voices"
    files = "dump" if dumps == 1 else "dumps"
    return [f"{len(found)} {words} in {dumps} {files}", ""] + rows
