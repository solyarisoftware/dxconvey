"""The 32 DX7 algorithms: routing data, Unicode block diagrams, and prose.

An *algorithm* is the fixed wiring of the six operators of a DX7 voice: which
operator modulates which, which operators reach the audio output (the
**carriers**), and where the single feedback path sits. Routing alone does not determine the sound: frequencies, levels,
envelopes and playing conditions matter too.

Provenance, per ``docs/instrument/references.md``:

* **Dexed** ``source/msfa/fm_core.cc`` — ``FmCore::algorithms[32]``.
  ``decode_dexed_table()`` interprets the local copy of the software flags.
  Tests compare this graph with our declarations, not a live upstream branch.
* the **algorithm chart printed on the DX7** itself (32 panels, carriers
  shaded, feedback drawn as a loop): every entry below was checked against it,
  panel by panel, while writing this file;
* **hexter** ``src/dx7_voice_render.c``, which spells all 32 algorithms out by
  hand (``op(OP_3, op(OP_5, op_sfb(OP_6, fb)) + op(OP_4, 0))`` is algorithm 7).
* the DX7 owner's manual: stacks are drawn top down, "the bottom operator of a
  stack is a carrier", and "in algorithms #4 and #6 the feedback is returned to
  the top modulator of the stack" — the only two multi-operator feedback
  loops of the 32.

``DEXED_TABLE`` below is a verbatim copy of Dexed's table (Apache-2.0, © Google
Inc. and Pascal Gauthier); it is a software reference, not a chip ROM dump. Everything else here is written from the sources above.

Two facts the diagrams make visible:

* operators are evaluated in a fixed order, OP6 first and OP1 last, and a
  modulation bus *accumulates*: that is how two or three operators can be
  summed onto the same operator (see ``_branches``);
* every algorithm has exactly one feedback path; 30 of the 32 wrap it around a
  single operator, algorithms 4 and 6 return it to another operator.

``docs/instrument/dx7-algorithms.md`` is generated from this module (``markdown_document``);
``tests/test_algorithms.py`` fails when the file on disk is stale.
"""

from __future__ import annotations

import textwrap

from dataclasses import dataclass
from typing import Optional, Sequence

from .figures import boxes
from .text import REPORT_WIDTH, plural

__all__ = [
    "ALGORITHMS",
    "DEXED_TABLE",
    "OPERATORS",
    "Algorithm",
    "Feedback",
    "Usage",
    "algorithm_section",
    "by_number",
    "decode_dexed_table",
    "describe",
    "diagram_problems",
    "markdown_document",
    "modulator_lines",
    "render_diagram",
    "summary",
]

OPERATORS = (1, 2, 3, 4, 5, 6)

#: The routing table of Dexed (``source/msfa/fm_core.cc``), one row per
#: algorithm, in the emulator's flag encoding. ``ops[i]`` describes the
#: operator that is *stored* at index ``i``, which is OP6 for ``i == 0`` down to
#: OP1 for ``i == 5``, because that is the order the chip evaluates them in.
#:
#: Per operator byte:
#:
#: * ``0x01`` / ``0x02``: write the result to modulation bus 1 / bus 2;
#: * ``0x04``: *add* to that bus instead of replacing it (this is what sums two
#:   modulators onto one carrier), or add to the audio output when no bus is
#:   selected;
#: * ``0x10`` / ``0x20``: read modulation bus 1 / bus 2 on the way in;
#: * ``0x40`` / ``0x80``: feedback into this operator / feedback out of it.
#:   Both bits on the same operator is a self loop; in algorithms 4 and 6 a
#:   second operator carries the ``0x80`` bit alone (OP4 and OP5) and the pair is
#:   read across operators, which is how the chip returns the feedback to the top
#:   modulator of the stack.  In rows 4 and 6 OP6 also carries both bits.
#:   A renderer that only looks for the both-bits case (Dexed's generic
#:   FmCore::render) treats these rows as a self loop on
#:   OP6.
DEXED_TABLE: tuple[tuple[int, ...], ...] = (
    (0xC1, 0x11, 0x11, 0x14, 0x01, 0x14),  # 1
    (0x01, 0x11, 0x11, 0x14, 0xC1, 0x14),  # 2
    (0xC1, 0x11, 0x14, 0x01, 0x11, 0x14),  # 3
    (0xC1, 0x11, 0x94, 0x01, 0x11, 0x14),  # 4
    (0xC1, 0x14, 0x01, 0x14, 0x01, 0x14),  # 5
    (0xC1, 0x94, 0x01, 0x14, 0x01, 0x14),  # 6
    (0xC1, 0x11, 0x05, 0x14, 0x01, 0x14),  # 7
    (0x01, 0x11, 0xC5, 0x14, 0x01, 0x14),  # 8
    (0x01, 0x11, 0x05, 0x14, 0xC1, 0x14),  # 9
    (0x01, 0x05, 0x14, 0xC1, 0x11, 0x14),  # 10
    (0xC1, 0x05, 0x14, 0x01, 0x11, 0x14),  # 11
    (0x01, 0x05, 0x05, 0x14, 0xC1, 0x14),  # 12
    (0xC1, 0x05, 0x05, 0x14, 0x01, 0x14),  # 13
    (0xC1, 0x05, 0x11, 0x14, 0x01, 0x14),  # 14
    (0x01, 0x05, 0x11, 0x14, 0xC1, 0x14),  # 15
    (0xC1, 0x11, 0x02, 0x25, 0x05, 0x14),  # 16
    (0x01, 0x11, 0x02, 0x25, 0xC5, 0x14),  # 17
    (0x01, 0x11, 0x11, 0xC5, 0x05, 0x14),  # 18
    (0xC1, 0x14, 0x14, 0x01, 0x11, 0x14),  # 19
    (0x01, 0x05, 0x14, 0xC1, 0x14, 0x14),  # 20
    (0x01, 0x14, 0x14, 0xC1, 0x14, 0x14),  # 21
    (0xC1, 0x14, 0x14, 0x14, 0x01, 0x14),  # 22
    (0xC1, 0x14, 0x14, 0x01, 0x14, 0x04),  # 23
    (0xC1, 0x14, 0x14, 0x14, 0x04, 0x04),  # 24
    (0xC1, 0x14, 0x14, 0x04, 0x04, 0x04),  # 25
    (0xC1, 0x05, 0x14, 0x01, 0x14, 0x04),  # 26
    (0x01, 0x05, 0x14, 0xC1, 0x14, 0x04),  # 27
    (0x04, 0xC1, 0x11, 0x14, 0x01, 0x14),  # 28
    (0xC1, 0x14, 0x01, 0x14, 0x04, 0x04),  # 29
    (0x04, 0xC1, 0x11, 0x14, 0x04, 0x04),  # 30
    (0xC1, 0x14, 0x04, 0x04, 0x04, 0x04),  # 31
    (0xC4, 0x04, 0x04, 0x04, 0x04, 0x04),  # 32
)

# --- Dexed table decoding ----------------------------------------------------


@dataclass(frozen=True)
class _Decoded:
    carriers: tuple[int, ...]
    modulations: tuple[tuple[int, int], ...]
    feedback_from: int
    feedback_to: int


def decode_dexed_table(row: Sequence[int]) -> _Decoded:
    """Run one row of :data:`DEXED_TABLE` through the chip's bus semantics.

    The operators are evaluated OP6 -> OP1. An operator reads the bus selected
    by its input flags, adds it to its own phase, and writes its output to the
    bus selected by its output flags — replacing the bus, or adding to it when
    the accumulate bit is set. Writing to no bus means "add to the output":
    those operators are the carriers.

    Returns carriers, the resulting ``(modulator, target)`` pairs, and the
    feedback endpoints.
    """
    bus: dict[int, Optional[set[int]]] = {1: None, 2: None}
    carriers: list[int] = []
    modulated_by: dict[int, set[int]] = {op: set() for op in OPERATORS}
    feedback_from = feedback_to = 0

    for index, flags in enumerate(row):
        op = 6 - index
        in_bus = 1 if flags & 0x10 else 2 if flags & 0x20 else 0
        out_bus = flags & 0x03
        accumulate = bool(flags & 0x04)

        if in_bus:
            modulated_by[op] |= bus[in_bus] or set()
        if out_bus == 0:
            carriers.append(op)
        elif accumulate and bus[out_bus] is not None:
            bus[out_bus] = bus[out_bus] | {op}
        else:
            bus[out_bus] = {op}
        if flags & 0x80:
            feedback_from = op
        if flags & 0x40:
            feedback_to = op

    modulations = tuple(
        (modulator, target)
        for target in OPERATORS
        for modulator in sorted(modulated_by[target], reverse=True)
    )
    return _Decoded(
        carriers=tuple(sorted(carriers)),
        modulations=modulations,
        feedback_from=feedback_from,
        feedback_to=feedback_to,
    )


# --- data model --------------------------------------------------------------


@dataclass(frozen=True)
class Feedback:
    """The single feedback path of an algorithm.

    ``source`` is the operator whose output is fed back; ``target`` is the
    operator whose phase it modulates. The two differ only in algorithms 4 and
    6, the two cases the DX7 manual calls out.
    """

    source: int
    target: int

    @property
    def is_self(self) -> bool:
        return self.source == self.target

    def describe(self) -> str:
        if self.is_self:
            return f"OP{self.source} on itself"
        return f"OP{self.source} → OP{self.target} (top modulator of the stack)"

    @property
    def mark(self) -> str:
        return f"↺OP{self.source}" if self.is_self else f"OP{self.source}⤴OP{self.target}"


@dataclass(frozen=True)
class Algorithm:
    """One DX7 algorithm: routing plus the notes that go with it."""

    number: int
    carriers: tuple[int, ...]
    modulations: tuple[tuple[int, int], ...]  # (modulator, target)
    feedback: Feedback
    label: str = ""
    character: str = ""
    typical: tuple[str, ...] = ()
    programming: str = ""
    note: str = ""
    conversion: str = ""

    def as_dict(self, usage: "Usage | None" = None) -> dict:
        """The algorithm as data: routing, feedback and the notes that go with it.

        ``usage`` adds how often a collection of voices uses it, which is what
        ``algorithm --in`` reports.
        """
        record = {
            "number": self.number,
            "carriers": list(self.carriers),
            "modulators": list(self.modulators),
            "depth": self.depth,
            "feedback": {
                "source": self.feedback.source,
                "target": self.feedback.target,
                "self": self.feedback.is_self,
                "describe": self.feedback.describe(),
            },
            "label": self.label,
            "character": self.character,
            "typical": list(self.typical),
            "programming": self.programming,
            "note": self.note,
            "conversion": self.conversion,
        }
        if usage is not None:
            record["usage"] = {
                "voices": usage.voices,
                "total": usage.total,
                "percent": usage.percent() or None,
                "examples": [
                    {"slot": slot, "voice": name, "file": filename}
                    for slot, name, filename in usage.examples
                ],
            }
        return record

    # — graph questions ---------------------------------------------------
    def modulated_by(self, op: int) -> tuple[int, ...]:
        """The operators whose output modulates ``op`` (highest OP number first)."""
        return tuple(
            sorted(
                (source for source, target in self.modulations if target == op),
                reverse=True,
            )
        )

    def targets(self, op: int) -> tuple[int, ...]:
        """The operators ``op`` modulates."""
        return tuple(sorted(target for source, target in self.modulations if source == op))

    @property
    def modulators(self) -> tuple[int, ...]:
        return tuple(op for op in OPERATORS if op not in self.carriers)

    @property
    def carrier_count(self) -> int:
        return len(self.carriers)

    @property
    def depth(self) -> int:
        """Number of operators of the longest serial chain (2 for `OP2 → OP1`)."""
        return max(self.levels().values()) + 1

    def levels(self) -> dict[int, int]:
        """Distance of every operator to the audio output, carriers at level 0."""
        level = {op: 0 for op in self.carriers}
        pending = [op for op in OPERATORS if op not in level]
        while pending:
            for op in list(pending):
                targets = self.targets(op)
                if targets and all(target in level for target in targets):
                    level[op] = 1 + max(level[target] for target in targets)
                    pending.remove(op)
        return level

    def carrier_tree(self, carrier: int) -> tuple[int, ...]:
        """Every operator that ends up modulating ``carrier``, transitively."""
        found: set[int] = set()
        frontier = list(self.modulated_by(carrier))
        while frontier:
            op = frontier.pop()
            if op in found:
                continue
            found.add(op)
            frontier.extend(self.modulated_by(op))
        return tuple(sorted(found))

    def shared_modulators(self) -> tuple[int, ...]:
        """Modulators that feed more than one operator (the "root" blocks)."""
        return tuple(
            op
            for op in self.modulators
            if len([t for s, t in self.modulations if s == op]) > 1
        )

    def stacked_modulators(self) -> tuple[int, ...]:
        """Modulators that are themselves modulated by another operator."""
        return tuple(op for op in self.modulators if self.modulated_by(op))

    # — structure in words ------------------------------------------------
    def chains(self) -> tuple[str, ...]:
        """One description per carrier: its shape, how many operators, and the term."""
        out = []
        bare = []
        for carrier in self.carriers:
            tree = self.carrier_tree(carrier)
            if not tree:
                bare.append(carrier)
                continue
            direct = self.modulated_by(carrier)
            kind = "branch" if len(direct) > 1 else "stack"
            out.append(f"{kind} of {len(tree) + 1}: {self._term(carrier)}")
        if bare:
            out.append("carrier only: " + ", ".join(f"OP{op}" for op in bare))
        return tuple(out)

    def structure(self) -> str:
        """The chains as one line, grouped when they repeat their shape.

        ``stack of 2: … | stack of 2: … | stack of 2: …`` says the same thing three
        times: three stacks of two.  The shape is counted once and the terms follow.
        """
        shapes: dict[str, list[str]] = {}
        for chain in self.chains():
            shape, _, term = chain.partition(": ")
            shapes.setdefault(shape, []).append(term)
        parts = []
        for shape, terms in shapes.items():
            count = len(terms)
            kind, _, size = shape.partition(" of ")
            many = (
                f"{count} {kind}s of {size}" if count > 1 and size else shape
            )
            parts.append(f"{many}: " + ", ".join(terms))
        return " | ".join(parts)

    def formula(self, op: Optional[int] = None) -> str:
        """The routing as a one line expression, e.g. ``OP6 → OP5 → OP4 → OP3``.

        ``+`` sums modulators onto the same target, ``;`` separates the terms
        that end on different carriers.
        """
        return "  ;  ".join(self._term(carrier) for carrier in self.carriers)

    def _term(self, op: int) -> str:
        sources = self.modulated_by(op)
        name = f"OP{op}"
        if not sources:
            return name
        if len(sources) == 1 and len(self.targets(sources[0])) == 1:
            return f"{self._term(sources[0])} → {name}"
        parts = []
        for source in sources:
            text = self._term(source)
            parts.append(f"({text})" if "→" in text else text)
        return " + ".join(parts) + f" → {name}"

    def role_lines(self) -> tuple[str, ...]:
        """Per operator: role, what it drives, and what its output level does."""
        level = self.levels()
        lines = []
        for op in reversed(OPERATORS):  # OP1 first, the way the panel lists them
            sources = self.modulated_by(op)
            targets = self.targets(op)
            if op in self.carriers:
                role = "carrier"
                does = "sets the volume of this component"
                if targets:
                    does += f"; it also modulates {', '.join(f'OP{t}' for t in targets)}"
            else:
                role = f"modulator (depth {level[op]})"
                if targets:
                    does = (
                        "sets how much this operator modulates "
                        + ", ".join(f"OP{t}" for t in targets)
                        + " → the brightness of that stage"
                    )
                else:  # pragma: no cover - every modulator modulates something
                    does = "unused"
            modulated = ", ".join(f"OP{s}" for s in sources) or "—"
            if self.feedback.is_self and self.feedback.source == op:
                modulated += " (feedback on itself)"
            if not self.feedback.is_self and self.feedback.target == op:
                modulated += f" (feedback from OP{self.feedback.source})"
            lines.append(f"| OP{op} | {role} | {', '.join(f'OP{t}' for t in targets) or '—'} | {modulated} | {does} |")
        return tuple(lines)


def _self(op: int) -> Feedback:
    return Feedback(op, op)


def _loop(source: int, target: int) -> Feedback:
    return Feedback(source, target)


#: The 32 algorithms in order. The routing of every entry is the routing
#: decoded from :data:`DEXED_TABLE` (tests check that), the prose is written
#: against the DX7 chart and the FM literature.
ALGORITHMS: tuple[Algorithm, ...] = (
    Algorithm(
        number=1,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 4), (6, 5)),
        feedback=_self(6),
        label="a 4-operator chain and a 2-operator pair",
        character=(
            "Two stacks side by side, and the shape every FM tutorial draws first. "
            "The deep stack OP6→OP5→OP4→OP3 builds its spectrum in three modulation "
            "steps, so it can go from a soft sine to a clangorous, bell-like tone by "
            "raising three output levels; OP2→OP1 is a plain pair that stays bright "
            "and simple. Because there are two carriers there are two independent "
            "amplitude envelopes: one component for the body and one for the attack "
            "or for a second partial is the classic use, and the feedback on OP6 "
            "colours every stage of the deep chain at once."
        ),
        typical=(
            "electric piano and tine sounds: a short bright pair for the attack, the deep chain for the body",
            "bells, marimba, glockenspiel, celesta",
            "plucked and struck basses, guitar-like attacks",
            "sounds that need one component to decay much faster than the other",
        ),
        programming=(
            "OP1 and OP3 are the two volumes, and their envelopes are the two parts "
            "of the sound. Bring the pair in first (OP2 high, OP1 low, fast decay), "
            "then add the deep chain: OP4 is the first modulation step (the general "
            "brightness of OP3), OP5 the second (roughness and extra sidebands), "
            "OP6 the third (the highest harmonics). Feedback on OP6 is the fastest "
            "way to a saw-like edge, and it is worth using the velocity and keyboard "
            "scaling of OP5/OP6 to make that edge appear only on hard playing."
        ),
        note=(
            "Algorithm 2 has the same routing with the feedback moved from the head "
            "of the deep chain to the head of the pair. The factory INIT voice is "
            "this algorithm with only OP1 audible (output level "
            "99, every other operator at 0), which is why an unprogrammed slot "
            "plays a pure sine. Nobody at Yamaha used it in the ROM1A cartridge: "
            "the manual's own worked example is not one of the 32 factory voices."
        ),
        conversion=(
            "Routing and stored feedback amount survive. Fractional scaling and "
            "AMS can affect carriers or modulators: carrier levels shape volume, "
            "modulator levels shape timbre. The actual supplement decides which "
            "settings need adaptation; stack depth is not a fidelity measure."
        ),
    ),
    Algorithm(
        number=2,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 4), (6, 5)),
        feedback=_self(2),
        label="algorithm 1 with the feedback on the short stack",
        character=(
            "The same two stacks as algorithm 1, but the feedback wraps OP2, the "
            "modulator of the small pair. The deep chain stays clean and sine-like "
            "while the pair becomes the buzzy, saw-like part of the sound. That "
            "inversion is what the DX7 factory presets use for sounds where the "
            "attack or a secondary layer has to be dirty while the body stays pure."
        ),
        typical=(
            "string ensembles and orchestras: the factory STRINGS 1, STRINGS 2 and ORCHESTRA are this algorithm, a clean four-operator chain plus a saw-like pair",
            "electric piano with a noisy tine attack and a clean body",
            "woodwinds and reeds where one component has an edge",
            "bass sounds with a click and a round sustain",
        ),
        programming=(
            "As algorithm 1, but the 'edge' control is OP2's feedback: with OP1's "
            "envelope short you get a click, with a long envelope a continuous "
            "buzz. OP2's output level sets how much of that buzz reaches the output."
        ),
        note="One-line difference from algorithm 1: the same routing, feedback on OP2.",
        conversion=(
            "A voice built on the noisy pair loses its character first if OP2 is "
            "converted with a different feedback amount or a different level range; "
            "the three modulation steps of the deep chain are far more forgiving."
        ),
    ),
    Algorithm(
        number=3,
        carriers=(1, 4),
        modulations=((2, 1), (3, 2), (5, 4), (6, 5)),
        feedback=_self(6),
        label="two 3-operator stacks",
        character=(
            "Two identical three-operator stacks, OP6→OP5→OP4 and OP3→OP2→OP1. Each "
            "carrier gets one modulation step and each modulation step gets its own "
            "modulator, which is the most controllable configuration of the DX7: "
            "one operator for the basic timbre, one for the roughness, one for the "
            "high end. Two carriers mean two independent envelopes, and with the "
            "feedback on OP6 only the right stack has the extra edge unless you "
            "balance them deliberately. It is a strong all-round algorithm: organ, "
            "brass, string and pad patches all live here."
        ),
        typical=(
            "organs and drawbar-like registrations (two stacks = two ranks)",
            "brass and string ensembles, where the two envelopes are slightly detuned or delayed",
            "clavinet, harpsichord, plucked strings: the factory CLAV 1 and PIANO 3 use this algorithm",
        ),
        programming=(
            "OP1/OP4 set the levels of the two ranks. OP2 and OP5 are the first "
            "modulation step of each (the main timbre), OP3 and OP6 the second (the "
            "edge); to keep the two stacks matched, copy the OP2/OP5 and OP3/OP6 "
            "settings, then break the symmetry on purpose for a livelier sound."
        ),
        note=(
            "The two stacks can be detuned against each other with OP4/OP1 fine "
            "tuning, which is how the DX7 gets chorus-like thickness without a "
            "second voice."
        ),
        conversion=(
            "Symmetric pairs of operators (OP2/OP5 and OP3/OP6) are where "
            "fractional key scaling is most visible: if only one of the two was "
            "scaled on the DX7II, the stack symmetry breaks on a DX7. AMS on "
            "OP2/OP3/OP5/OP6 is remapped 0-7 → 0-3."
        ),
    ),
    Algorithm(
        number=4,
        carriers=(1, 4),
        modulations=((2, 1), (3, 2), (5, 4), (6, 5)),
        feedback=_loop(4, 6),
        label="two 3-operator stacks, feedback across the stack",
        character=(
            "Routing of algorithm 3, feedback of neither stack's head but the "
            "carrier of the second stack: OP4's output is returned to OP6, two "
            "operators further up. The loop therefore mixes a full modulation step "
            "back into the top of the chain, which produces a harder, more metallic "
            "and less predictable spectrum than a self loop: the manual lists "
            "algorithms 4 and 6 as the two exceptions where feedback is not wrapped "
            "around a single operator. Percussive and mechanical timbres are its "
            "natural home."
        ),
        typical=(
            "metallic and mechanical percussion: cowbell, woodblock, gong attacks",
            "electric piano and clavi with a rattling edge",
            "aggressive brass and 'screaming' lead sounds",
        ),
        programming=(
            "Keep the feedback low and use it as a texture control, not as a level: "
            "at high values the loop dominates and the pitch content becomes noisy. "
            "OP6's envelope now shapes when the loop is active, so a short OP6 "
            "envelope gives the metallic part only to the attack."
        ),
        note=(
            "Three-operator feedback loop (OP4 → OP6 → OP5 → OP4). Dexed's Mk I engine "
            "returns OP4 to OP6; its generic and OPL engines use self-feedback on OP6."
        ),
        conversion=(
            "Note the loop when checking a converted voice: the DX7II stores one "
            "feedback amount for the algorithm, and a converter that wraps it around "
            "OP4 instead of returning it to OP6 changes the timbre of the whole "
            "second stack."
        ),
    ),
    Algorithm(
        number=5,
        carriers=(1, 3, 5),
        modulations=((2, 1), (4, 3), (6, 5)),
        feedback=_self(6),
        label="three 2-operator pairs",
        character=(
            "Three independent pairs, each a modulator onto its own carrier. "
            "Nothing is shared, so the result is close to additive synthesis with "
            "three coloured partials: each pair can be tuned to its own ratio and "
            "given its own envelope, and the feedback on OP6 makes the third pair "
            "the 'sawtooth' one. It is the most used and the most forgiving "
            "algorithm of the DX7: almost any harmonic recipe can be built here, "
            "and one pair can be left as a pure sine for the fundamental."
        ),
        typical=(
            "organs and flutes with several registrations",
            "tubular bells, glockenspiel, celesta: the factory ORCH-CHIME and TUB BELLS use it",
            "electric piano: the factory E.PIANO 1 has OP2 at ratio 14.00 modulating OP1 for the tine; the other operators are at 1.00",
            "two- and three-part additive pads, choirs",
        ),
        programming=(
            "Set the pairs to harmonic ratios of the fundamental (1, 2, 3, 4, 6, 8) "
            "and shape them with their own envelopes; OP2, OP4, OP6 control the "
            "brightness of their own pair only. Feedback on OP6 turns that pair into "
            "a near-sawtooth, which is the fastest route to a rich 'analogue' "
            "sound on the DX7."
        ),
        note="The DX9 (4 operators) borrowed this one as its algorithm 5.",
        conversion=(
            "Each pair keeps independent operator envelopes. DX7II unison detune "
            "acts between allocated copies of the whole voice, not between these "
            "carriers. Topology alone does not establish conversion fidelity."
        ),
    ),
    Algorithm(
        number=6,
        carriers=(1, 3, 5),
        modulations=((2, 1), (4, 3), (6, 5)),
        feedback=_loop(5, 6),
        label="three pairs, feedback across the last one",
        character=(
            "Algorithm 5 with the second multi-operator loop: the carrier of the "
            "third pair, OP5, is fed back into its own modulator OP6. This can "
            "give the pair a rough or metallic edge. The other pairs are outside the loop."
        ),
        typical=(
            "percussion: snare noise, cymbals, metal sheets, hammer noises",
            "bells and gongs whose upper partials must be inharmonic",
            "layered sounds where one pair is the 'dirt' and the others the tone",
        ),
        programming=(
            "Treat the third pair as a noise generator: OP6's level and the feedback "
            "amount set the density, OP5's envelope sets where the noise sits in "
            "time. Keep its carrier level modest, or it will mask the two tuned "
            "pairs. OP3/OP1 carry the pitch of the sound."
        ),
        note=(
            "Two-operator feedback loop (OP5 → OP6). Dexed's Mk I engine returns "
            "OP5 to OP6; its generic and OPL engines use self-feedback on OP6."
        ),
        conversion=(
            "Feedback routing is preserved. Acoustic equivalence does not follow "
            "from that: emulator loop handling, supplements and performance data "
            "must be checked separately."
        ),
    ),
    Algorithm(
        number=7,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 3), (6, 5)),
        feedback=_self(6),
        label="a pair plus two summed modulators",
        character=(
            "The first algorithm where two operators are summed onto the same "
            "carrier: OP6↺→OP5 and OP4 both land on OP3. In the chip this is a bus "
            "that accumulates, and the audible result is a carrier modulated by two "
            "independent sine waves — effectively two FM tones in one operator, "
            "which is how the DX7 gets a body and a metallic ring into the same "
            "note. The pair OP2→OP1 provides a second, independent component."
        ),
        typical=(
            "tuned percussion and plucked sounds with an inharmonic ring: the factory MARIMBA is this algorithm",
            "electric piano with a metallic tine on top of a warm body",
            "basses with a click that can be shaped separately from the sustain",
        ),
        programming=(
            "OP4 is the 'character' modulator and OP6→OP5 the 'ring': put them at "
            "different ratios (for instance OP4 at 1.00, OP5 at 7.00) so their "
            "sidebands interleave. Both sum into OP3, so both levels add up: lower "
            "OP4 as you raise OP5. The whole second modulator is one chain with one "
            "feedback at its head."
        ),
        note=(
            "First of the 'summed onto one carrier' algorithms: the chart draws two "
            "lines converging into OP3, the chip adds both modulation buses."
        ),
        conversion=(
            "AMS can affect carriers and modulators. Controller EG-bias ranges "
            "have DX7 function counterparts, shared across the instrument; the "
            "register explains recomposition and per-voice scope limitations."
        ),
    ),
    Algorithm(
        number=8,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 3), (6, 5)),
        feedback=_self(4),
        label="a pair plus a summed pair, feedback on the bare modulator",
        character=(
            "Same two-modulator sum as algorithm 7, but the feedback sits on OP4, "
            "the modulator that is not itself modulated. A self-modulating modulator "
            "is the DX7's canonical sawtooth generator, so OP4 contributes a whole "
            "harmonic series instead of a single sine, and OP6→OP5 contributes the "
            "tuned part. It is the most-used shape for solo instruments: one rich "
            "modulator for the body, one chain for the expression."
        ),
        typical=(
            "solo brass, saxophone and trumpet with a saw-like body",
            "plucked strings: the factory GUITAR 1 is this algorithm",
            "clarinet, oboe and reeds",
            "leads and 'sync-like' sounds, aggressive organs",
        ),
        programming=(
            "OP4 with feedback is the sound; its output level is the master "
            "brightness control of OP3. Add OP6→OP5 on top for formants, and give "
            "OP5's envelope a slow attack to make the second layer 'bloom' after "
            "the attack. OP2→OP1 remains available for a clean second component."
        ),
        note=(
            "Feedback on a modulator that is itself unmodulated: the most direct "
            "sawtooth in the DX7."
        ),
        conversion=(
            "Feedback amount and routing transfer. Controller ranges have "
            "separate DX7 function counterparts; they require recomposition and "
            "cannot retain DX7II per-voice scope inside a DX7 voice file."
        ),
    ),
    Algorithm(
        number=9,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 3), (6, 5)),
        feedback=_self(2),
        label="a pair plus a clean summed pair, feedback on the small stack",
        character=(
            "The third arrangement of the same two-modulator sum: the feedback has "
            "moved to OP2, the modulator of the small pair. OP3 is modulated by a "
            "clean OP6→OP5 chain and a clean OP4, so the main sound stays harmonic "
            "and controllable, while the second component is the bright saw-like "
            "one. It is the 'polite' member of the 7-8-9 family."
        ),
        typical=(
            "electric piano and organ mixtures with a bright secondary layer",
            "flutes and Pan flutes with breath noise",
            "plucked basses where the attack is dirty and the body clean",
        ),
        programming=(
            "Balance OP3 (the harmonic body, from OP4 and OP6→OP5) against OP1 (the "
            "buzzy component from OP2 with feedback); OP2's decay time is what makes "
            "the effect an attack or a sustain."
        ),
        note="Same routing as algorithms 7 and 8; the feedback placement is the difference.",
        conversion=(
            "Nothing algorithm-specific is lost: the risk in a conversion is on the "
            "levels, and here they are split between a clean and a dirty component, "
            "so a small scaling error is heard as a change of balance rather than as "
            "a wrong timbre."
        ),
    ),
    Algorithm(
        number=10,
        carriers=(1, 4),
        modulations=((2, 1), (3, 2), (5, 4), (6, 4)),
        feedback=_self(3),
        label="a 3-operator stack with feedback plus two summed modulators",
        character=(
            "Two different ideas in one algorithm: the left stack OP3↺→OP2→OP1 is a "
            "three-operator chain whose head carries the feedback, so it behaves like "
            "a sawtooth feeding a sine feeding the output; the right carrier OP4 is "
            "modulated by both OP5 and OP6, which gives it two independent formant "
            "peaks. Strong, expressive and slightly uneven: it is a favourite for "
            "wind and brass solos because a single feedback control shapes the whole "
            "left half of the sound."
        ),
        typical=(
            "brass and saxophone solos, trumpet with a rip",
            "sound effects built from one noisy component: the factory TAKE OFF is this algorithm",
            "bowed strings with a reedy edge",
            "double reeds (oboe, bassoon) and harmonica",
        ),
        programming=(
            "Feedback on OP3 gives the overall 'reed' character of the first "
            "component; OP6 and OP5 then add the two formants to the second. Use "
            "different ratios for OP5 and OP6 (odd multiples work well for reeds) "
            "and let their envelopes differ so the formants move."
        ),
        note=(
            "OP3's feedback-shaped output modulates OP2, which modulates OP1."
        ),
        conversion=(
            "Pitch EG range is mapped by the declared factors; fractional scaling "
            "has no DX7 voice-file destination. Their audible effects depend on "
            "actual source settings, not a simple multiplier from stack depth."
        ),
    ),
    Algorithm(
        number=11,
        carriers=(1, 4),
        modulations=((2, 1), (3, 2), (5, 4), (6, 4)),
        feedback=_self(6),
        label="a clean 3-operator stack plus two summed modulators",
        character=(
            "Same split as algorithm 10 but the feedback is back at the head of the "
            "modulation chain for the second carrier (OP6, one of the two modulators "
            "of OP4). The left stack becomes a clean chain of sines, the right side "
            "gets the sawtooth flavour. It is the tidier of the two and works well "
            "when the two halves have to be tuned against each other."
        ),
        typical=(
            "brass sections and horns (rather than solos)",
            "clavinet, harpsichord, plucked steel strings",
            "layered organs with one dirty rank",
        ),
        programming=(
            "OP6 with feedback is the character modulator of OP4; OP5 is the second "
            "modulator of the same carrier and stays clean, which is how you keep "
            "the two formants separate. The left stack is now a textbook three-op "
            "chain: OP3 the brightness, OP2 the roughness."
        ),
        conversion=(
            "The two halves of the voice use different operators, so a partial "
            "conversion (say, only the AMS remap) damages the dirty half first: "
            "check OP6's level and feedback against the original."
        ),
    ),
    Algorithm(
        number=12,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 3), (6, 3)),
        feedback=_self(2),
        label="three summed modulators plus a feedback pair",
        character=(
            "OP3 is modulated by three independent operators at once (OP4, OP5 and "
            "OP6), which is the densest modulation the DX7 can apply to one carrier: "
            "the spectrum fills up quickly and can be shaped into formants, noise "
            "bands or metallic clusters. The second component is a plain pair whose "
            "modulator OP2 carries the feedback, so it stays simple and bright."
        ),
        typical=(
            "metallic percussion, gongs, cymbals, industrial textures",
            "inharmonic bells and 'prepared piano' effects",
            "aggressive layered leads and organs",
        ),
        programming=(
            "Give the three modulators different ratios and different envelopes: "
            "several non-integer ratios (5.13, 7.21, 11.37) produce noise-like "
            "clusters, harmonic ones (1.00, 2.00, 3.00) a thick tone with movable "
            "formants. Because three modulation amounts sum into OP3, small level "
            "changes have a large effect; start with them low."
        ),
        note=(
            "The bus accumulates three times: this is the maximum number of "
            "simultaneous modulators of a single carrier in the DX7."
        ),
        conversion=(
            "Three summed modulators are where the DX7II's finer level and scaling "
            "resolution is worth most; on a DX7 the same settings are slightly "
            "coarser and the noise-like content can shift. Nothing is lost "
            "structurally: the algorithm is identical on both machines."
        ),
    ),
    Algorithm(
        number=13,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 3), (6, 3)),
        feedback=_self(6),
        label="three summed modulators, feedback on one of them",
        character=(
            "Algorithm 12 with the feedback moved from OP2 to OP6, one of the three "
            "modulators of the main carrier. The dense modulation cluster now "
            "contains a sawtooth component, which pushes it towards noise and "
            "inharmonic metal, while the second component (OP2→OP1) is perfectly "
            "clean. Use it when the metallic layer must be aggressive and the tuned "
            "layer must not."
        ),
        typical=(
            "metal percussion, snare-like noise on top of a tuned note",
            "clangorous bells and tam-tam",
            "organs with a percussive upper rank",
        ),
        programming=(
            "OP6's feedback sets how noisy the cluster is; OP4 and OP5 then tune "
            "what is left of the harmonic content. Keep OP1's level audible, it is "
            "the only entirely predictable part of the sound."
        ),
        conversion=(
            "The feedback is inside a three-modulator sum, so it is the parameter "
            "most sensitive to a conversion: a small change in feedback or in OP6's "
            "level is heard as 'more noise' instead of 'louder'."
        ),
    ),
    Algorithm(
        number=14,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 4), (6, 4)),
        feedback=_self(6),
        label="a double-modulated carrier and a plain pair",
        character=(
            "One carrier gets two modulation stages: OP3 is modulated by OP4, which "
            "is modulated by OP5 and OP6 at once; OP1 is modulated by OP2. The "
            "asymmetry is the point — one component has a two-step spectrum with an "
            "extra modulator at the top, the other is a plain pair. It sounds like "
            "two related instruments playing together, which is why it is a good "
            "home for plucked and struck sounds that need an attack and a ring."
        ),
        typical=(
            "acoustic guitar, harp, koto and other plucked strings",
            "marimba and wooden percussion",
            "two-layer pads where one layer is more complex",
        ),
        programming=(
            "OP5 and OP6 both modulate OP4: use OP5 for the body (ratio 1 or 2) and "
            "OP6 for the ring (higher ratio, shorter envelope). OP4's envelope then "
            "decides how long the bright part of the second component lasts."
        ),
        note=(
            "Same as algorithm 15 with the feedback on OP6 instead of OP2."
        ),
        conversion=(
            "The plucked character usually depends on the envelopes of OP5/OP6, "
            "which are identical on the DX7; the DX7II-only additions to watch are "
            "the pitch EG range (it changes the attack pitch sweep of every "
            "operator in the stack) and fractional scaling on OP4."
        ),
    ),
    Algorithm(
        number=15,
        carriers=(1, 3),
        modulations=((2, 1), (4, 3), (5, 4), (6, 4)),
        feedback=_self(2),
        label="a clean double-modulated carrier plus a feedback pair",
        character=(
            "The mirror of algorithm 14: the complex two-modulator carrier is left "
            "clean and the simple pair carries the feedback. It is the more "
            "predictable of the two, and the one to choose when the second component "
            "has to be a bright attack while the main component stays smooth."
        ),
        typical=(
            "pianos and electric pianos with a percussive lower layer",
            "string ensembles and steel drums: the factory STRINGS 3 and STEEL DRUM are this algorithm",
            "flutes and whistles with breath noise",
            "plucked basses: clean fundamental, dirty attack",
        ),
        programming=(
            "OP2 with feedback is the attack; OP5/OP6 shape the main component "
            "(OP5 the body, OP6 the ring). Keeping OP2's envelope shorter than OP5's "
            "is what separates the two layers in time."
        ),
        conversion=(
            "Nothing algorithm-specific: as in the other two-component algorithms, "
            "the risk is in the balance between the layers, not in the routing."
        ),
    ),
    Algorithm(
        number=16,
        carriers=(1,),
        modulations=((2, 1), (3, 1), (4, 3), (5, 1), (6, 5)),
        feedback=_self(6),
        label="one carrier, three branches (two of them chains)",
        character=(
            "A single carrier and everything else modulating it: OP2, the chain "
            "OP4→OP3 and the chain OP6→OP5 all arrive at OP1. One carrier means one "
            "amplitude envelope for the whole sound, which is what you want for a "
            "solo voice, and the three modulation sources can be tuned and shaped "
            "independently, which gives a very wide range of spectra inside one "
            "note: from a rich brass to a formant-heavy vocal sound."
        ),
        typical=(
            "solo brass, trombone, trumpet, synth brass",
            "one-envelope instruments of every family: the factory FLUTE 1, BASS 1, GUITAR 2 and TIMPANI are all this algorithm",
            "saxophone, clarinet and other solo wind instruments",
            "string ensembles where one envelope has to carry everything",
        ),
        programming=(
            "OP1's level is the only volume. Build the spectrum with the three "
            "sources: the chain OP6↺→OP5 is the main colour, OP4→OP3 the second "
            "formant, OP2 the simple brightness. Because everything lands on one "
            "operator, the sum of the three levels determines the overall "
            "brightness: raise one only while lowering another to keep the balance."
        ),
        note=(
            "Two of the three branches are chains, so this algorithm has three "
            "usable modulation depths at three different ratios: the classic "
            "single-envelope solo layout."
        ),
        conversion=(
            "Keyboard level scaling exists on both machines; EG-bias ranges "
            "have separate DX7 function counterparts. Per-operator settings can "
            "affect carriers or modulators. A single carrier does not remove "
            "the need to assess the actual supplement and performance data."
        ),
    ),
    Algorithm(
        number=17,
        carriers=(1,),
        modulations=((2, 1), (3, 1), (4, 3), (5, 1), (6, 5)),
        feedback=_self(2),
        label="one carrier, three branches, feedback on the plain one",
        character=(
            "Algorithm 16 with the feedback moved from the head of the OP6→OP5 chain "
            "to the plain modulator OP2. The chains stay clean and the simple "
            "modulator becomes saw-like: a bright, cutting sound with a very stable "
            "harmonic structure, popular for leads that must sit in a mix."
        ),
        typical=(
            "synth leads, 'solo synth' sounds, brass with a bite",
            "clavinet and funk keyboards",
            "aggressive basses",
        ),
        programming=(
            "OP2 with feedback is the master brightness of the only carrier; the "
            "other two sources add formants. Since OP2 is not modulated by anything, "
            "its spectrum depends only on the feedback value, which makes it the "
            "most predictable 'richness' control of the algorithm."
        ),
        conversion=(
            "Same as algorithm 16: a single carrier concentrates every conversion "
            "error of the operator-level parameters."
        ),
    ),
    Algorithm(
        number=18,
        carriers=(1,),
        modulations=((2, 1), (3, 1), (4, 1), (5, 4), (6, 5)),
        feedback=_self(3),
        label="one carrier, three summed branches, one of them a chain",
        character=(
            "The densest single-carrier algorithm: OP1 is modulated by OP2, OP3 and "
            "OP4 at once, and OP4 is the end of the chain OP6→OP5→OP4. Almost "
            "anything can be produced — vocal formants, inharmonic metal, thick "
            "brass — and almost nothing is automatically musical: the three levels "
            "have to be balanced by ear. It is also the algorithm that shows the "
            "DX7's limitation most clearly, because the summed modulation index "
            "grows quickly with each level."
        ),
        typical=(
            "vocal and formant sounds, 'aaah' and 'eeeh' choirs",
            "clangorous metal, gongs, industrial percussion",
            "very rich brass and organ tuttis: the factory BRASS 3, SYN-LEAD 1, PIANO 2 and REFS WHISL are this algorithm",
        ),
        programming=(
            "Give the three sources different ratios and different envelopes and "
            "keep every level in the lower half of its range; the chain OP6→OP5→OP4 "
            "supplies the harmonic series, OP2 and OP3 the extra partials. Because "
            "everything is one carrier, the amplitude envelope is the same for the "
            "whole sound."
        ),
        note=(
            "Three summed modulators, one of them a chain of three: the maximum "
            "modulation density of the DX7."
        ),
        conversion=(
            "Fractional scaling acts per operator. On a carrier it changes "
            "level; on a modulator it changes downstream timbre. Its effect is "
            "not a fixed multiplier of stack depth."
        ),
    ),
    Algorithm(
        number=19,
        carriers=(1, 4, 5),
        modulations=((2, 1), (3, 2), (6, 4), (6, 5)),
        feedback=_self(6),
        label="a shared modulator driving two carriers",
        character=(
            "The first 'root' algorithm: OP6, with its feedback, modulates OP4 and "
            "OP5 at the same time. Two carriers that receive exactly the same "
            "modulation move together as one timbre, so they can be detuned against "
            "each other for thickness without the sound breaking apart — "
            "the practical way to get a wide unison on the DX7. OP3→OP2→OP1 is a "
            "separate three-operator stack for the attack or a second component."
        ),
        typical=(
            "detuned unison leads, brass sections that must sound as one instrument",
            "organs with two coupled ranks plus a percussive rank",
            "basses where a second carrier doubles the fundamental an octave down",
            "the factory PIANO 1: OP4 at 1.00 and OP5 at 1.58 (about 792 cents above ratio 1), both fed by OP6 as their shared brightness, and the OP3→OP2→OP1 stack for the attack",
        ),
        programming=(
            "Tune OP4 and OP5 to the same ratio for a unison (or to 1.00 and 2.00 "
            "for an octave) and detune them a few units against each other; OP6's "
            "level then sets the brightness of both at once. The stack OP6↺ alone "
            "means one brightness control for the pair."
        ),
        note=(
            "First of the algorithms where one modulator drives more than one "
            "carrier (the 'root' building block): its level controls both carriers "
            "together."
        ),
        conversion=(
            "Carrier ratios and operator detune remain. DX7II unison detune acts "
            "between allocated copies of the whole voice, not these carriers, "
            "and needs separate reconstruction."
        ),
    ),
    Algorithm(
        number=20,
        carriers=(1, 2, 4),
        modulations=((3, 1), (3, 2), (5, 4), (6, 4)),
        feedback=_self(3),
        label="a shared modulator with feedback plus two summed modulators",
        character=(
            "Both kinds of sharing in one algorithm: OP3, with feedback, modulates "
            "OP1 and OP2 (a saw-like source shared by two carriers), and OP4 is "
            "modulated by OP5 and OP6 at once (two formants on one carrier). It is "
            "the classic organ-like layout of the middle of the chart: two twinned "
            "components plus one independent one."
        ),
        typical=(
            "organs with coupled ranks (the two shared carriers) and one percussion rank",
            "harpsichord and other two-rank plucked sounds",
            "ensemble strings with a shared brightness",
        ),
        programming=(
            "OP3 is the shared brightness of the OP1/OP2 pair: one level sets both. "
            "OP5 and OP6 then shape OP4 independently; give them different envelopes "
            "to make OP4 evolve while the pair stays static."
        ),
        conversion=(
            "The shared modulator makes two operators move as one, so per-operator "
            "DX7II settings (fractional scaling, AMS) on OP1/OP2 are best kept "
            "identical in the original: if they are not, part of the doubling is a "
            "DX7II artefact that a DX7 will not reproduce."
        ),
    ),
    Algorithm(
        number=21,
        carriers=(1, 2, 4, 5),
        modulations=((3, 1), (3, 2), (6, 4), (6, 5)),
        feedback=_self(3),
        label="two shared modulators driving two pairs of carriers",
        character=(
            "Four carriers driven by two modulators: OP3 (with feedback) modulates "
            "OP1 and OP2, OP6 modulates OP4 and OP5. Both pairs are therefore "
            "internally locked in timbre and can be detuned within themselves, which "
            "gives two thick, independent components — the widest simple 'two "
            "orchestras' algorithm of the DX7."
        ),
        typical=(
            "thick pads, choirs and string sections in two layers",
            "organs with two coupled divisions",
            "wide unison leads with a second detuned layer",
        ),
        programming=(
            "Tune OP1/OP2 and OP4/OP5 as two detuned pairs and use OP3/OP6 as the "
            "two brightness controls; keep OP6's envelope independent if the second "
            "layer has to enter later. With four carriers the total output level is "
            "high, so lower the carrier levels accordingly."
        ),
        note=(
            "The algorithm with the most operators feeding the output directly "
            "through pairs: four carriers, two of them modulated in pairs."
        ),
        conversion=(
            "Operator detune is retained. Unison detune acts between copies of "
            "the entire voice, not algorithm carriers; its audible loss depends "
            "on active voice mode, not carrier count alone."
        ),
    ),
    Algorithm(
        number=22,
        carriers=(1, 3, 4, 5),
        modulations=((2, 1), (6, 3), (6, 4), (6, 5)),
        feedback=_self(6),
        label="one modulator shared by three carriers",
        character=(
            "OP6, with feedback, drives three carriers (OP3, OP4 and OP5) at once, "
            "so three tuned sines receive the same saw-like modulation; OP2→OP1 is a "
            "fourth, independent component. The factory BRASS 1 and BRASS 2 are this "
            "algorithm, and they show what it is for: BRASS 1 has OP3, OP4 and OP5 at "
            "ratio 1.00 with a couple of units of detune between them, brightened "
            "together by OP6 at feedback 7, with OP2→OP1 at ratio 0.50 for the low "
            "body; BRASS 2 is the same wiring an octave lower, all six operators at "
            "0.50. The "
            "same shape is an organist's algorithm: a single brightness control for a "
            "three-rank chord, with one rank that can be shaped separately."
        ),
        typical=(
            "organs and accordions with several coupled ranks",
            "brass sections: the factory BRASS 1 and BRASS 2 use it with three carriers detuned against each other by a couple of units, at ratio 1.00 in BRASS 1 and an octave lower in BRASS 2",
            "pads built from a fundamental plus two harmonics, all brightened together",
            "ensembles where only one part is allowed to change over time",
        ),
        programming=(
            "Choose the ratios of OP3/OP4/OP5 for what you want to hear: a chord of "
            "partials (2, 3, 4) for organ-like registrations, or all at 1.00 with a "
            "few units of detune spread between them — the factory way — for brass "
            "that beats against itself. OP6 then sets how bright the whole group is, "
            "so its envelope is a filter-like control over all three carriers at once; "
            "OP1 keeps its own modulator and can be shaped separately."
        ),
        conversion=(
            "Routing is retained. AMS, controller recomposition and performance "
            "settings still affect the transfer; three carriers do not guarantee "
            "acoustic equivalence."
        ),
    ),
    Algorithm(
        number=23,
        carriers=(1, 2, 4, 5),
        modulations=((3, 2), (6, 4), (6, 5)),
        feedback=_self(6),
        label="one bare carrier, a pair and two shared-modulator carriers",
        character=(
            "Mostly additive: OP1 is bare, OP3 modulates OP2, and the feedback "
            "modulator OP6 drives OP4 and OP5 "
            "together. It is the shape to use when a sound is built from sines and "
            "only the upper partials should be coloured."
        ),
        typical=(
            "organs and additive pads with a clean fundamental",
            "bells and vibraphones: the factory VIBE 1 puts the modulated pair at ratio 14.00 over three additive partials",
            "bell-like sounds where two partials brighten together",
            "layered basses: clean sine fundamental plus coloured harmonics",
        ),
        programming=(
            "Tune OP4/OP5 as harmonics above OP6's ratio and let OP6's level set "
            "their brightness; keep OP1 (the pure sine) at a modest level for the "
            "fundamental, and OP3 above OP2 for the third component."
        ),
        conversion=(
            "Routing is retained. AMS, scaling and controller/performance settings "
            "can still affect additive components; topology does not make "
            "discarding those settings harmless."
        ),
    ),
    Algorithm(
        number=24,
        carriers=(1, 2, 3, 4, 5),
        modulations=((6, 3), (6, 4), (6, 5)),
        feedback=_self(6),
        label="five carriers, one of them shared",
        character=(
            "Five carriers and a single modulator: OP6 (which also carries the "
            "feedback) modulates OP3, OP4 and OP5 together, while OP1 and OP2 are "
            "bare sines. The sound is additive with a common 'sheen' on the upper "
            "three partials — a very clean way to build a spectrum where only the "
            "upper part moves."
        ),
        typical=(
            "drawbar organs, additive pads",
            "glassy and bell-like tones with a fixed fundamental",
            "test and calibration sounds: sine plus controlled harmonics",
        ),
        programming=(
            "OP1/OP2 set the fundamental and the second harmonic cleanly; OP3/OP4/OP5 "
            "are tuned to 3, 4, 5 (or any other set of partials) and share OP6 as "
            "their shared brightness contour. Each carrier keeps its own amplitude "
            "envelope; OP6 does not replace those volume envelopes."
        ),
        conversion=(
            "OP6's modulation and each carrier envelope are retained. Supplement "
            "settings on carriers still matter; keeping carrier levels alone "
            "does not establish preservation of the sound."
        ),
    ),
    Algorithm(
        number=25,
        carriers=(1, 2, 3, 4, 5),
        modulations=((6, 4), (6, 5)),
        feedback=_self(6),
        label="five carriers, one modulator on two of them",
        character=(
            "The most additive algorithm with a modulated pair: five carriers, of "
            "which OP4 and OP5 are both modulated by OP6. Sines at the base, a pair "
            "of related partials on top, one shared brightness control. It is the "
            "classic choice for organ registrations and for anything that has to be "
            "built from scratch as a spectrum."
        ),
        typical=(
            "organs, accordions, glass harmonica",
            "additive pads and choirs built from pure partials",
            "the 'all sines' test patch: with OP6 at zero this is five additively mixed sines",
        ),
        programming=(
            "Set OP1..OP5 as the partials you want (they are all carriers) and use "
            "OP6 to colour the pair OP4/OP5. With OP6's level at zero the algorithm "
            "is pure additive synthesis. With OP6 nonzero, self-feedback changes "
            "the modulation heard through OP4 and OP5."
        ),
        note=(
            "The 'organ' algorithm: the largest number of carriers (five) with a "
            "single modulator left over."
        ),
        conversion=(
            "Carrier ratios and operator detune remain. Unison detune acts on "
            "whole-voice copies; AMS, scaling and controller/performance effects "
            "must be assessed from the actual source."
        ),
    ),
    Algorithm(
        number=26,
        carriers=(1, 2, 4),
        modulations=((3, 2), (5, 4), (6, 4)),
        feedback=_self(6),
        label="a pair, a bare carrier, and two summed modulators",
        character=(
            "Three carriers with three different roles: OP1 is bare, OP2 is modulated "
            "by OP3, and OP4 is modulated by both OP5 and OP6 (one of them carrying "
            "the feedback). A compact, useful layout for sounds that need a clean "
            "component, a medium one and a rich one at the same time."
        ),
        typical=(
            "plucked and struck instruments with a clear attack",
            "organs with a percussive rank",
            "basses with a defined fundamental and a coloured upper part",
        ),
        programming=(
            "OP4 (with OP5 and OP6) is the rich component, OP2 the medium one, "
            "OP1 the clean one; their three carrier envelopes are independent, which "
            "makes this a good algorithm for imitating an instrument whose parts "
            "decay at different rates."
        ),
        conversion=(
            "AMS and scaling can affect carriers and modulators. Check actual "
            "settings on all six operators; the register distinguishes remapping "
            "from settings a DX7 voice file cannot hold."
        ),
    ),
    Algorithm(
        number=27,
        carriers=(1, 2, 4),
        modulations=((3, 2), (5, 4), (6, 4)),
        feedback=_self(3),
        label="a feedback pair, a bare carrier, and a clean pair",
        character=(
            "Algorithm 26 with the feedback moved to OP3, the modulator of the "
            "middle carrier. The result is a clean rich component (OP5/OP6 → OP4) "
            "and a saw-like middle component, with OP1 still bare. Slightly more "
            "'electronic' sounding than 26 and a good source of bright, stable "
            "harmonics."
        ),
        typical=(
            "clavinet, electric piano, DX-style 'analogue' basses",
            "brass and reeds with a buzzy edge",
            "layered leads: clean fundamental, buzzy middle, clean top",
        ),
        programming=(
            "Feedback on OP3 sets the buzz of the middle component only; OP5 and OP6 "
            "shape the rich one. Keeping OP1 bare is what preserves the pitch "
            "clarity of the sound."
        ),
        conversion=(
            "AMS is shared by both machines; the DX7II extends its range to 0-7. "
            "Values above 3 are remapped to the DX7 range, and the register "
            "states which operators and settings actually change."
        ),
    ),
    Algorithm(
        number=28,
        carriers=(1, 3, 6),
        modulations=((2, 1), (4, 3), (5, 4)),
        feedback=_self(5),
        label="a feedback three-operator stack, a plain pair and a bare carrier",
        character=(
            "One three-operator stack with feedback (OP5↺→OP4→OP3), a plain pair (OP2→OP1) and a "
            "bare carrier (OP6). Three components, each with its own envelope, and "
            "only one of them modulated twice: a compact and very controllable "
            "layout, used a lot for basses and organs where one part must be rich "
            "and the others plain."
        ),
        typical=(
            "bass sounds with a buzzy overtone and a clean fundamental",
            "organs: one bright rank plus two plain ones",
            "electric piano with a separate bell component",
        ),
        programming=(
            "OP5's feedback and OP4's level shape the coloured component; OP6 is a "
            "free extra sine, which is worth using as the fundamental if OP3's "
            "component is too complex, or as an extra partial an octave above."
        ),
        conversion=(
            "A bare carrier (OP6) is the safest part of any converted voice, so this "
            "algorithm gives a converter a fallback: if the modulated components "
            "change, the bare sine keeps the pitch and the body of the sound."
        ),
    ),
    Algorithm(
        number=29,
        carriers=(1, 2, 3, 5),
        modulations=((4, 3), (6, 5)),
        feedback=_self(6),
        label="two pairs and two bare carriers",
        character=(
            "Four carriers, two of them modulated once: almost additive, with two "
            "coloured partials and two clean sines. A general-purpose 'build the "
            "spectrum yourself' algorithm."
        ),
        typical=(
            "organs and additive pads with two bright partials",
            "bell and marimba sounds where only some partials are coloured",
            "layered basses and twinned leads",
        ),
        programming=(
            "Two independent brightness controls (OP4 for OP3, OP6 for OP5), the "
            "same feedback caveat as in the other 'one modulator per carrier' "
            "algorithms: the self loop of OP6 only matters when OP5 is audible."
        ),
        conversion=(
            "Nothing algorithm-specific is lost; four carriers mean four independent "
            "volume envelopes, which survive the conversion unchanged."
        ),
    ),
    Algorithm(
        number=30,
        carriers=(1, 2, 3, 6),
        modulations=((4, 3), (5, 4)),
        feedback=_self(5),
        label="a feedback three-operator stack and three bare carriers",
        character=(
            "One three-operator stack (OP5↺→OP4→OP3) plus three bare carriers: "
            "OP1, OP2 and OP6. It is among the sparsest of the "
            "'feedback plus carriers' algorithms: a single complex component with "
            "plenty of room around it."
        ),
        typical=(
            "solo instruments with a simple low-partial backing",
            "organs with one bright rank",
            "basses and bass clarinets",
        ),
        programming=(
            "Keep OP3's component as the main body and use OP6/OP2 as extra sines "
            "(fundamental doubling, fifth, octave); the feedback on OP5 only affects "
            "that one chain."
        ),
        conversion=(
            "The three bare carriers retain their routing, but AMS/scaling and "
            "controller/performance data can still change their levels. Carrier "
            "count does not guarantee preservation of the sound."
        ),
    ),
    Algorithm(
        number=31,
        carriers=(1, 2, 3, 4, 5),
        modulations=((6, 5),),
        feedback=_self(6),
        label="five carriers, one modulated by a feedback modulator",
        character=(
            "Almost purely additive: five carriers, and only OP5 is modulated — by "
            "OP6, which carries the feedback. It is the algorithm for a sound that "
            "is four clean sines plus one saw-like partial."
        ),
        typical=(
            "organs and simple additive tones with one bright rank",
            "the 'one sawtooth plus four sines' recipe",
            "test sounds: five sines can be tuned to any interval set",
        ),
        programming=(
            "Four sines plus a saw: set OP6's feedback to taste, OP6's level as the "
            "brightness of the fifth component. Everything else is level and "
            "envelope work."
        ),
        conversion=(
            "Five carriers do not establish a lossless transfer. DX7II unison "
            "detune acts between whole-voice copies; controller, scaling and "
            "performance settings remain separate considerations."
        ),
    ),
    Algorithm(
        number=32,
        carriers=(1, 2, 3, 4, 5, 6),
        modulations=(),
        feedback=_self(6),
        label="six carriers, no modulation",
        character=(
            "All six operators feed the output directly. With feedback at zero, "
            "each can contribute a sine component. Raising feedback can give OP6 "
            "a richer, sometimes saw-like spectrum without changing the other five."
        ),
        typical=(
            "additive organs, drawbar registrations, sine stacks: the factory E.ORGAN 1 is this algorithm with the six operators at ratios 0.50 / 1.01 / 1.50 / 0.50 / 1.00 / 3.00, detuned against each other",
            "five sine components plus a brighter layer from OP6",
            "diagnostics: isolate one carrier at a time to compare frequencies",
        ),
        programming=(
            "Everything is a carrier: six levels and six envelopes make the sound, "
            "and the frequency ratios choose the partials. OP6's feedback is the only "
            "shaping control; at zero the algorithm is pure additive synthesis."
        ),
        note=(
            "No modulation between operators: the only algorithm in which feedback sits on "
            "a carrier that nothing else uses. Feedback still changes OP6's audible "
            "waveform even though it modulates no other operator."
        ),
        conversion=(
            "Six carrier routes are retained. Carrier AMS/scaling can change "
            "their levels; unison detune acts between whole-voice copies. Read "
            "the source register rather than inferring fidelity from routing."
        ),
    ),
)


#: The 32 voices of the factory **ROM1A** cartridge, Yamaha's original voice ROM,
#: as ``(slot, name, algorithm, feedback)``. Decoded with this package's own DX7
#: decoder from the ROM1A dump (a DX7 32-voice bank, format 0x09, 4,104 bytes) as
#: mirrored in ``mmontag/dx7-synth-js``; cross-checked against the published DX7
#: voice data sheet of slot 11, E.PIANO 1 -- algorithm 5, feedback 6, output levels
#: 99/58/99/89/99/79 for OP1..OP6, ratios 1/14/1/1/1/1 -- which is exactly what the
#: decoder produces.  **The fourth column is the feedback of the dump**, not the
#: operator's key sync bit that shares its byte: ``test_the_rom1a_table_is_the_dump``
#: compares all 32 rows with the ROM1A dump.  Reproduce the table with
#: ``python3 -m dxconvey show voice rom1a.syx``, one line per voice of the cartridge.
ROM1A_VOICES: tuple[tuple[int, str, int, int], ...] = (
    ( 1, "BRASS 1"   , 22, 7),
    ( 2, "BRASS 2"   , 22, 7),
    ( 3, "BRASS 3"   , 18, 6),
    ( 4, "STRINGS 1" ,  2, 7),
    ( 5, "STRINGS 2" ,  2, 7),
    ( 6, "STRINGS 3" , 15, 7),
    ( 7, "ORCHESTRA" ,  2, 7),
    ( 8, "PIANO 1"   , 19, 6),
    ( 9, "PIANO 2"   , 18, 5),
    (10, "PIANO 3"   ,  3, 4),
    (11, "E.PIANO 1" ,  5, 6),
    (12, "GUITAR 1"  ,  8, 7),
    (13, "GUITAR 2"  , 16, 7),
    (14, "SYN-LEAD 1", 18, 7),
    (15, "BASS 1"    , 16, 7),
    (16, "BASS 2"    , 17, 7),
    (17, "E.ORGAN 1" , 32, 0),
    (18, "PIPES 1"   , 19, 7),
    (19, "HARPSICH 1",  5, 1),
    (20, "CLAV 1"    ,  3, 5),
    (21, "VIBE 1"    , 23, 5),
    (22, "MARIMBA"   ,  7, 0),
    (23, "KOTO"      ,  2, 7),
    (24, "FLUTE 1"   , 16, 5),
    (25, "ORCH-CHIME",  5, 7),
    (26, "TUB BELLS" ,  5, 7),
    (27, "STEEL DRUM", 15, 5),
    (28, "TIMPANI"   , 16, 7),
    (29, "REFS WHISL", 18, 2),
    (30, "VOICE 1"   ,  7, 7),
    (31, "TRAIN"     ,  5, 7),
    (32, "TAKE OFF"  , 10, 0),
)

#: Every factory voice these notes name is one of the 32 of Yamaha's **ROM1A**
#: cartridge — the DX7's original voice ROM.  The DX7II's VRC banks reuse several of
#: those names with other contents (BRASS 2 is algorithm 18 there, STRINGS 3 is 2,
#: E.ORGAN 1 is 20), so a reader who looks the name up in those banks finds another
#: voice: the notes have to say which set they mean.
FACTORY_SET = (
    "the factory voices named in these notes are the 32 of Yamaha's DX7 ROM1A "
    "cartridge; the DX7II's VRC banks reuse several of those names with other contents"
)


def factory_voices(number: int) -> tuple[str, ...]:
    """Names of the ROM1A factory voices that use this algorithm (may be empty)."""
    return tuple(name for _slot, name, algorithm, _fb in ROM1A_VOICES if algorithm == number)


def by_number(number: int) -> Algorithm:
    """The algorithm with this 1-based number (the number printed on the DX7)."""
    if not 1 <= number <= len(ALGORITHMS):
        raise ValueError(f"algorithm number must be 1..{len(ALGORITHMS)}, got {number}")
    return ALGORITHMS[number - 1]


# --- diagram rendering -------------------------------------------------------

BOX_W = 5  # interior width of an operator box: "│ OP6 │"
BOX = BOX_W + 2
HOOK = 3  # columns needed to the right of a box for its feedback loop
GAP = 2
LEVEL_PITCH = 4  # 3 rows of operator box + 1 row of wiring

#: the four directions of a cell, as the drawing layer names them
_U, _D, _L, _R = boxes.UP, boxes.DOWN, boxes.LEFT, boxes.RIGHT

#: the grid of one algorithm: a cell is a set of line directions
_Canvas = boxes.Boxes


def _layout(alg: Algorithm) -> tuple[dict[int, int], dict[int, int], dict[int, int], int]:
    """Levels, lanes, x positions (box left edge) of the operators, and the width."""
    levels = alg.levels()
    lanes = {op: i for i, op in enumerate(sorted(alg.carriers))}
    for level in range(1, max(levels.values()) + 1):
        ops = [op for op in OPERATORS if levels[op] == level]
        wants = {
            op: sum(lanes[target] for target in alg.targets(op)) / len(alg.targets(op))
            for op in ops
        }
        cursor = None
        for op in sorted(ops, key=lambda op: (wants[op], op)):
            lane = int(round(wants[op]))
            if cursor is not None and lane <= cursor:
                lane = cursor + 1
            lanes[op] = lane
            cursor = lane

    hooked = {alg.feedback.source} if alg.feedback.is_self else set()
    hooked_lanes = {lanes[op] for op in hooked}
    left: dict[int, int] = {}
    x = 0
    for lane in sorted(set(lanes.values())):
        left[lane] = x
        x += BOX + (HOOK if lane in hooked_lanes else 0) + GAP
    x_left = {op: left[lanes[op]] for op in OPERATORS}
    return levels, lanes, x_left, x


def _draw(alg: Algorithm) -> _Canvas:
    """Build the character grid of one algorithm (the renderer's only entry)."""
    levels, _lanes, x_left, width = _layout(alg)
    max_level = max(levels.values())
    y_top = {op: (max_level - levels[op]) * LEVEL_PITCH for op in OPERATORS}
    x_mid = {op: x_left[op] + BOX // 2 for op in OPERATORS}

    height = (max_level + 1) * LEVEL_PITCH + 3
    width += 1
    if not alg.feedback.is_self:
        width = x_left[alg.feedback.source] + BOX + 4
    canvas = _Canvas(width, height)

    # operator boxes
    for op in OPERATORS:
        x, y = x_left[op], y_top[op]
        incoming = bool(alg.modulated_by(op))
        outgoing = bool(alg.targets(op)) or op in alg.carriers
        canvas.frame(x, y, BOX, 3)
        canvas.write(x + 1, y + 1, f" OP{op} ")
        if incoming:
            canvas.cells.pop((x + BOX // 2, y), None)
            canvas.write(x + BOX // 2, y, "▼")
        if outgoing:
            canvas.cells.pop((x + BOX // 2, y + 2), None)
            canvas.write(x + BOX // 2, y + 2, "┬")

    # modulation wires: one row of wiring per source level, rails shared per target
    for level in range(1, max_level + 1):
        row = (max_level - level) * LEVEL_PITCH + (LEVEL_PITCH - 1)
        for op in [o for o in OPERATORS if levels[o] == level]:
            for target in alg.targets(op):
                a, b = sorted((x_mid[op], x_mid[target]))
                for x in range(a + 1, b):
                    canvas.line(x, row, _L, _R)
                canvas.line(x_mid[op], row, _U)
                canvas.line(x_mid[target], row, _D)
                if a != b:
                    canvas.line(a, row, _R)
                    canvas.line(b, row, _L)

    # carriers to the output
    out_row = max_level * LEVEL_PITCH + (LEVEL_PITCH - 1)
    carrier_x = [x_mid[op] for op in sorted(alg.carriers)]
    for x in carrier_x:
        canvas.line(x, out_row, _U)
    for x in range(min(carrier_x) + 1, max(carrier_x)):
        canvas.line(x, out_row, _L, _R)
    if min(carrier_x) != max(carrier_x):
        canvas.line(min(carrier_x), out_row, _R)
        canvas.line(max(carrier_x), out_row, _L)
    out_x = (min(carrier_x) + max(carrier_x)) // 2
    canvas.line(out_x, out_row, _D)
    canvas.write(out_x, out_row + 1, "▼")
    canvas.write(out_x - 3, out_row + 2, "OUTPUT")

    # feedback
    feedback = alg.feedback
    if feedback.is_self:
        op = feedback.source
        x, y = x_left[op], y_top[op]
        riser = x + BOX + HOOK - 1
        canvas.write(x + BOX, y + 1, "◀")
        canvas.write(x + BOX + 1, y + 1, "─")
        canvas.write(riser, y + 1, "╮")
        canvas.write(x + BOX - 1, y + 2, "┴")
        for cx in range(x + BOX, riser):
            canvas.line(cx, y + 2, _L, _R)
        canvas.write(riser, y + 2, "╯")
    else:
        source, target = feedback.source, feedback.target
        rail_x = x_left[source] + BOX + 2
        y_source = y_top[source] + 1
        y_target = y_top[target] + 1
        canvas.write(x_left[source] + BOX - 1, y_source, "├")
        for x in range(x_left[source] + BOX, rail_x):
            canvas.line(x, y_source, _L, _R)
        canvas.write(rail_x, y_source, "╯")
        for y in range(y_target + 1, y_source):
            canvas.line(rail_x, y, _U, _D)
        canvas.line(rail_x, y_target, _L, _D)
        canvas.write(rail_x, y_target, "╮")
        canvas.write(x_left[target] + BOX, y_target, "◀")
        for x in range(x_left[target] + BOX + 1, rail_x):
            canvas.line(x, y_target, _L, _R)

    return canvas


def diagram_problems(alg: Algorithm) -> list[str]:
    """Self check of one diagram: no hidden overlap, every operator drawn once.

    Every cell is either empty, a line, or one of the glyphs the renderer places
    on purpose (arrows, junctions, feedback hooks). A line running *through*
    such a glyph would be an overlap that the glyph hides, so the two must
    agree; ``tests/test_algorithms.py`` checks all 32 diagrams with this.
    """
    canvas = _draw(alg)
    problems: list[str] = []
    for (x, y), bits in canvas.cells.items():
        glyph = canvas.words.get((x, y))
        if glyph is None:
            if bits not in boxes.GLYPHS:
                problems.append(f"({x},{y}) line {bits} has no glyph")
        elif glyph in _GLYPH_BITS:
            hidden = bits & ~_GLYPH_BITS[glyph]
            if hidden:
                problems.append(f"({x},{y}) {glyph!r} hides line bits {hidden}")
        elif bits:
            problems.append(f"({x},{y}) {glyph!r} carries line bits {bits}")
    rows = "\n".join(canvas.render())
    for op in OPERATORS:
        if rows.count(f" OP{op} ") != 1:
            problems.append(
                f"OP{op}: label drawn {plural(rows.count(f' OP{op} '), 'time')}"
            )
    if rows.count("OUTPUT") != 1:
        problems.append("OUTPUT label missing")
    return problems


_GLYPH_BITS = {
    "─": _L | _R,
    "│": _U | _D,
    "┌": _D | _R,
    "┐": _D | _L,
    "└": _U | _R,
    "┘": _U | _L,
    "├": _U | _D | _R,
    "┤": _U | _D | _L,
    "┬": _D | _L | _R,
    "┴": _U | _L | _R,
    "┼": _U | _D | _L | _R,
    "╮": _D | _L,
    "╯": _U | _L,
    "▼": _U | _D,
    "◀": _R,
}


def render_diagram(alg: Algorithm, *, title: bool = False, indent: int = 0) -> str:
    """The algorithm as a Unicode block diagram, printed top down.

    Operators are boxes, signal flows downwards, the box at the bottom of a
    stack is a carrier that reaches the output, `▼` is a modulation input and
    the rounded `◀─╮` on the right of a box is its feedback loop.
    """
    canvas = _draw(alg)
    body = [(" " * indent + row).rstrip() if row else "" for row in canvas.render()]
    if title:
        body = [summary(alg)] + [""] + body
    return "\n".join(body)


def summary(alg: Algorithm, *, number: bool = True) -> str:
    """One line description: carriers, feedback, routing."""
    head = f"algorithm {alg.number}" if number else ""
    parts = [
        f"carriers {' '.join(f'OP{op}' for op in alg.carriers)}",
        f"feedback {alg.feedback.describe()}",
    ]
    if head:
        return f"{head}  ·  " + "  ·  ".join(parts)
    return "  ·  ".join(parts)


def modulator_lines(alg: Algorithm) -> str:
    """The modulation links grouped by target: ``OP6 → OP5 → OP4 → OP3``."""
    groups = []
    for target in OPERATORS:
        sources = alg.modulated_by(target)
        if not sources:
            continue
        groups.append(" + ".join(f"OP{s}" for s in sources) + f" → OP{target}")
    return " · ".join(groups) if groups else "none: all six operators are carriers"


def _paragraph(title: str, text: str, *, width: int = REPORT_WIDTH, indent: str = "") -> list[str]:
    """A small headed paragraph, wrapped to the terminal width."""
    import textwrap

    if not text:
        return []
    lines = [f"{indent}  {title}"]
    lines += textwrap.wrap(
        text,
        width=width,
        initial_indent=indent + "    ",
        subsequent_indent=indent + "    ",
    )
    return lines + [""]


def describe(alg: Algorithm, *, indent: int = 2, width: int = REPORT_WIDTH) -> str:
    """The reference sheet of one algorithm as plain text, for stdout.

    The title is the algorithm's own name — ``five`` is *three 2-operator pairs* —
    and the fields below carry the carriers, the modulators, the feedback and the
    structure: the one-line summary would repeat two of them two lines apart.
    """
    pad = " " * indent
    lines = [
        f"{pad}algorithm {alg.number}  ·  {alg.label}",
        f"{pad}  carriers    {' '.join(f'OP{op}' for op in alg.carriers)}",
        f"{pad}  modulators  {modulator_lines(alg)}",
        f"{pad}  feedback    {alg.feedback.describe()}",
        f"{pad}  structure   {alg.structure()}",
        "",
        render_diagram(alg, indent=indent + 2),
        "",
    ]
    lines += _paragraph("how it sounds", alg.character, width=width, indent=pad)
    lines += [f"{pad}  typical sounds"]
    for item in alg.typical:
        lines += textwrap.wrap(
            f"· {item}",
            width=width,
            initial_indent=pad + "    ",
            subsequent_indent=pad + "      ",
        )
    lines += [""]
    lines += _paragraph("programming it", alg.programming, width=width, indent=pad)
    if alg.note:
        lines += _paragraph("note", alg.note, width=width, indent=pad)
    return "\n".join(lines).rstrip()


# --- the document ------------------------------------------------------------


@dataclass(frozen=True)
class Usage:
    """How often an algorithm is used by a collection of voices."""

    voices: int
    total: int = 0
    examples: tuple[tuple[int, str, str], ...] = ()  # (slot, voice name, file name)

    def percent(self) -> str:
        if not self.total:
            return ""
        return f"{100 * self.voices / self.total:.1f} %"


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    return singular if count == 1 else (plural or singular + "s")


def _branches() -> list[int]:
    """Algorithms where two or more modulators land on the same operator."""
    return [
        alg.number
        for alg in ALGORITHMS
        if any(len(alg.modulated_by(op)) > 1 for op in OPERATORS)
    ]


def _roots() -> list[int]:
    """Algorithms where one modulator drives more than one operator."""
    return [alg.number for alg in ALGORITHMS if alg.shared_modulators()]


def _bare_carriers() -> list[int]:
    """Algorithms with at least one carrier that nothing modulates."""
    return [
        alg.number
        for alg in ALGORITHMS
        if any(not alg.modulated_by(op) for op in alg.carriers)
    ]


def _number_list(numbers: Sequence[int]) -> str:
    return ", ".join(str(number) for number in numbers)


_DIAGRAM_LEGEND = """\
    ┌─────┐        an operator: a sine oscillator with its own envelope,
    │ OP5 │        frequency ratio, level scaling and keyboard scaling
    └──┬──┘
       │
    ┌──▼──┐        ▼  modulation input: the operator above adds its output
    │ OP1 │           to the phase of this one, i.e. it modulates it
    └──┬──┘
       │
    ┌──▼──┐
    │ OP3 │◀─╮      ◀─╮ a feedback loop: the operator's own output is fed
    └──┬──┴──╯         back into its phase, which turns the sine into
       │               something close to a sawtooth as the amount rises
       └──┬───┘
          ▼
       OUTPUT      the operator reaches the audio output: it is a carrier.
                   Carriers are the ones drawn at the bottom of a stack,
                   and the only ones whose output level acts as a volume
"""


def _block_table(alg: Algorithm, usage: Optional[Usage]) -> list[str]:
    lines = [
        "| | |",
        "| --- | --- |",
        f"| **carriers** | {' '.join(f'OP{op}' for op in alg.carriers)}"
        f" ({alg.carrier_count} of 6 operators reach the output) |",
        f"| **modulators** | {modulator_lines(alg)} |",
        f"| **feedback** | {alg.feedback.describe()} |",
        f"| **formula** | `{alg.formula()}` |",
        f"| **structure** | {alg.structure().replace(' | ', '  ;  ')} |",
    ]
    factory = factory_voices(alg.number)
    if factory:
        lines.append(
            f"| **factory ROM1A voices** | {', '.join(factory)} —"
            f" {len(factory)} of the 32 voices of Yamaha's original voice ROM"
            " (Appendix B) |"
        )
    else:
        lines.append(
            "| **factory ROM1A voices** | none of the 32 voices of Yamaha's "
            "original voice ROM uses this algorithm |"
        )
    # A stripped row must not leave a blank line splitting surviving table rows.
    if usage is not None:
        if usage.voices:
            examples = ", ".join(
                f'*{name}* (slot {slot}, {filename})'
                for slot, name, filename in usage.examples
            )
            lines.append(
                PRIVATE_BEGIN
                + f"| **in this collection** | {usage.voices} distinct"
                f" {_plural(usage.voices, 'voice')} ({usage.percent()})"
                + (f", e.g. {examples}" if examples else "")
                + " |"
                + PRIVATE_END
            )
        else:
            lines.append(PRIVATE_BEGIN + "| **in this collection** | not used |" + PRIVATE_END)
    return lines


def algorithm_section(alg: Algorithm, usage: Optional[Usage] = None) -> str:
    """The reference sheet of one algorithm, as markdown."""
    out: list[str] = [f"### Algorithm {alg.number} · {alg.label}", ""]
    out += _block_table(alg, usage)
    out += ["", "".join(["```text\n", render_diagram(alg), "\n```"]), ""]
    out += [f"**How it sounds.** {alg.character}", ""]
    out += ["**Typical sounds**", ""]
    out += [f"- {item}" for item in alg.typical]
    out += ["", f"**Programming it.** {alg.programming}", ""]
    if alg.note:
        out += [f"*{alg.note}*", ""]
    out += ["**Operator by operator**", ""]
    out += [
        "| op | role | modulates | modulated by | its output level |",
        "| --- | --- | --- | --- | --- |",
    ]
    out += list(alg.role_lines())
    out += [""]
    conversion = (
        "The algorithm itself is identical on a DX7 and on a DX7II: the routing is "
        "not part of the 35 bytes of the AMEM supplement, so it converts unchanged. "
        "What a DX7II → DX7 move can change is what the operators are asked to do "
        "with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). "
    )
    if alg.conversion:
        conversion += alg.conversion
    out += [f"**If the voice comes from a DX7II.** {conversion}", ""]
    return "\n".join(out)


#: the markers around the corpus half of the document: the counts of one
#: set of voices, stripped by the public build (see `publication.py`).
PRIVATE_BEGIN = "<!-- private -->"
PRIVATE_END = "<!-- /private -->"


def markdown_document(
    usage: Optional[dict[int, Usage]] = None,
    *,
    overview: bool = True,
) -> str:
    """``docs/instrument/dx7-algorithms.md``: the whole reference, generated.

    ``usage`` maps algorithm numbers to how often a voice collection uses them;
    pass ``None`` to leave the statistics out (the shipped document includes
    them, see ``tests/test_algorithms.py``).
    """
    from .documentation import generated_frontmatter

    total = next((item.total for item in (usage or {}).values() if item.total), 0)
    out: list[str] = [
        generated_frontmatter("algorithms").rstrip(),
        "",
        "# The 32 DX7 algorithms — routing, diagrams and what they sound like",
        "",
        "**[both]** An **algorithm** connects six operators. Follow the diagram to",
        "see which operators you hear directly and which shape the sound of others.",
        "The routing survives DX7II-to-DX7 conversion; the sound can still change.",
        "",
        "The panel and `dxconvey` number the algorithms **1–32**. The packed voice",
        "stores **0–31** in the low five bits at offset 110, not in the DX7II",
        "supplement. For example, stored value 0 selects algorithm 1.",
        "",
        "**" + FACTORY_SET[0].upper() + FACTORY_SET[1:] + ".**",
        "",
        "---",
        "",
        "## What Yamaha says about the diagrams",
        "",
        "The following four passages come from the",
        "[DX7 Operating Manual](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en)",
        "(text edition; see Appendix C for links):",
        "",
        "> The DX7 has 32 different pre-programmed algorithms. The 32 algorithms are",
        "> displayed graphically along the top of the control panel above the selector",
        "> keys. Taking algorithm number one as an example, the lowest two operators",
        "> - 1 and 3 - are carriers. The four operators above the carriers will",
        "> function as modulators. The output of operator 6 is fed back (feedback) to",
        "> its input. — *FM Tone Generation, 3. Algorithms*",
        "",
        "That single paragraph fixes the layout of every diagram below (carriers at the",
        "bottom, modulators above) **and** the routing of algorithm 1, which is why",
        "algorithm 1 is the manual's own worked example and the first entry here.",
        "",
        "> When the operator is used as a carrier the envelope data determines the",
        "> volume envelope of the note produced. When the operator is used as a",
        "> modulator the envelope data determines the timbre envelope of the note",
        "> produced. — *FM Tone Generation in the DX7, 3) Envelope Data*",
        "",
        "> One operator in each of the 32 algorithms has its output fed back to its",
        "> input. This is the feedback operator. The amount of feedback applied can be",
        "> adjusted over a range of 0 to 7. By increasing the FEEDBACK level the",
        "> harmonics are increased, resulting in the generation of noise-like sounds.",
        "> — *Edit Mode, FEEDBACK*",
        "",
        "> This configuration [carrier with carrier] results in a pure sine wave",
        "> output from both operators. The combination of these waveforms can sound",
        "> much like a conventional organ. — *Basic Operator Functions, 2) Carrier",
        "> and Carrier*",
        "",
        "And for the two machines: *\u201cThe basic Voice of the new DX is almost exactly",
        "the same as that of the original DX7\u201d* (DX7II FD/D Owner's Manual, the \u201cNew\u201d",
        "chapter). This describes the shared design, not a check of every routing.",
        "",
        "Everything else in this file is FM practice (how a given depth, ratio or",
        "envelope behaves), cross-checked against the factory voices of Yamaha's own",
        "ROM1A cartridge: Appendix B lists the algorithm of each of those 32 voices.",
        "",
        "---",
        "",
        "## How to read the diagrams",
        "",
        "Signal flows downwards, the way the chart printed on the DX7 draws it: the",
        "operators at the bottom of a stack are the carriers, and the operators above",
        "them modulate it.",
        "",
        "```text",
        _DIAGRAM_LEGEND.rstrip("\n"),
        "```",
        "",
        "A **carrier** adds its output to the voice output; a **modulator** never",
        "reaches the output, it only perturbs the phase of the operator below it.",
        "These are typical effects, not predictions for every patch:",
        "",
        "| parameter | on a carrier | on a modulator |",
        "| --- | --- | --- |",
        "| output level (OL) | the volume of that component | how much modulation is applied → the brightness |",
        "| envelope | the amplitude envelope you hear | how the brightness changes over time |",
        "| ratio / detune | the pitch of an audible partial | the position of the sidebands it creates |",
        "| feedback | can enrich the carrier's spectrum | can change the spectrum driving the next operator |",
        "| velocity / key scaling | louder or quieter notes | brighter or duller notes |",
        "",
        "Where two or three operators feed the same target, the diagram shows a rail",
        "that joins them before they enter: the DX7 adds those modulation amounts",
        "(the OPS chip accumulates them on a modulation bus). That is why algorithms",
        f"{_number_list(_branches())} have multiple inputs to one operator.",
        "The target can itself be a modulator: in algorithm 14, OP5 and OP6",
        "feed OP4, which feeds OP3. The opposite pattern, a shared modulator,",
        f"occurs in {_number_list(_roots())}. Algorithm 20 has both patterns.",
        "",
        "## The four building blocks",
        "",
        "All 32 algorithms are combinations of four shapes (the same vocabulary the",
        "DX7 literature uses for them):",
        "",
        "| block | shape | what it gives | algorithms |",
        "| --- | --- | --- | --- |",
        "| **stacked** | one or more modulators in series, ending on one carrier | each extra operator adds a layer of sidebands: the deeper the stack, the more the timbre depends on several envelopes | "
        f"{_number_list([1, 3])} (four and three deep) |",
        "| **branch** | two or more modulators summed onto one operator | several envelopes can shape the same modulation input | "
        f"{_number_list(_branches())} |",
        "| **root** | one modulator driving two or more carriers | several carriers that move together in timbre, so they can be detuned against each other without breaking apart | "
        f"{_number_list(_roots())} |",
        "| **carrier only** | a carrier with no other operator feeding it | a sine component unless self-feedback changes its spectrum | "
        f"{_number_list(_bare_carriers())} (algorithm 32 is six of them) |",
        "",
        "Only one operator per algorithm can carry the feedback, and only in",
        "algorithms 4 and 6 is the feedback returned to a *different* operator (the",
        "carrier of the stack back into its own top modulator).",
        "",
    ]
    if overview:
        out += ["## The algorithms at a glance", ""]
        head = "| # | carriers | modulators | feedback | formula |"
        rule = "| --- | --- | --- | --- | --- |"
        if usage is not None and total:
            head += PRIVATE_BEGIN + " voices |" + PRIVATE_END
            rule += PRIVATE_BEGIN + " --- |" + PRIVATE_END
        out += [head, rule]
        for alg in ALGORITHMS:
            row = (
                f"| **{alg.number}** | {' '.join(f'OP{op}' for op in alg.carriers)} "
                f"| {modulator_lines(alg)} | {alg.feedback.describe()} "
                f"| `{alg.formula()}` |"
            )
            if usage is not None and total:
                item = usage.get(alg.number)
                row += PRIVATE_BEGIN + f" {item.voices if item else 0} |" + PRIVATE_END
            out.append(row)
        out.append("")
        if usage is not None and total:
            out.append(
                PRIVATE_BEGIN
                + f"The last column counts the {total} distinct voices of the dumps"
                " that were read (a voice used by several slots is counted once)."
                + PRIVATE_END
            )
            out.append("")
        else:
            # the same sentence `docs tuning` gives: a column that vanishes without
            # saying why is a document that disagrees with itself in silence
            out += [
                PRIVATE_BEGIN
                + "The dumps were not found when this document was generated, so the "
                "counts are missing: run the generator with `--in DIR`."
                + PRIVATE_END,
                "",
            ]
    out += ["## The algorithms, one by one", ""]
    for alg in ALGORITHMS:
        out.append(algorithm_section(alg, (usage or {}).get(alg.number)))
    out += [
        "---",
        "",
        "## Where this data comes from",
        "",
        "The chart, the software tables and the renderers answer different questions:",
        "",
        "* **Dexed** `source/msfa/fm_core.cc`: all 32 rows of `FmCore::algorithms`",
        "  matched `DEXED_TABLE` on 2026-12-29. These are software flags, not the",
        "  OPS ROM encoding. Tests compare the local rows with the declared graphs.",
        "  For algorithms 4 and 6 the decoder reads the return from OP4 and OP5",
        "  respectively to OP6. Dexed's generic feedback branch tests both flags",
        "  on one operator and does not implement these multi-operator loops.",
        "  The OPL engine also uses self-feedback. Dexed's `EngineMkI::render`",
        "  uses `compute_fb3` and `compute_fb2` for the two stack returns.",
        "  Hexter explicitly saves feedback from OP4 and OP5 in those cases;",
        "  see [feedback](feedback.md) §7 for the engine comparison.",
        "* the **algorithm chart printed on the DX7** itself (32 panels, carriers",
        "  shaded, feedback drawn as a loop), checked panel by panel while writing",
        "  this file;",
        "* **hexter** `src/dx7_voice_render.c`, which spells every algorithm out by",
        "  hand, e.g. `output = op(OP_3, op(OP_5, op_sfb(OP_6, fb)) + op(OP_4, 0)) +",
        "  op(OP_1, op(OP_2, 0))` for algorithm 7.",
        "",
        "The DX7 owner's manual supplies the vocabulary (stack, carrier, modulator)",
        "and the behaviour of the feedback; the per-algorithm timbre notes are FM",
        "practice, not vendor documentation, and they are cross-checked against the",
        "factory voices of Appendix B.",
        "",
        "---",
        "",
        "## Appendix A — how each claim was verified",
        "",
        "| claim | source | kind |",
        "| --- | --- | --- |",
        "| the routing of the 32 algorithms: carriers, modulators, feedback | DX7 chart and local graph checks against the Dexed table; hexter provides a separate implementation | chart and software comparison |",
        "| algorithm 1 has OP1 and OP3 as carriers and the feedback on OP6 | the Yamaha sentence quoted above (DX7 Operating Manual, *FM Tone Generation, 3. Algorithms*) | official |",
        "| on a carrier the envelope is the volume, on a modulator it is the timbre | same manual, *FM Tone Generation in the DX7, 3) Envelope Data* | official |",
        "| one feedback operator per algorithm, range 0-7, more feedback = more harmonics and eventually noise | same manual, *Edit Mode, FEEDBACK* | official |",
        "| algorithms 4 and 6 return the feedback to the top modulator of the stack instead of to the operator itself | DX7 manual, *Feedback is available in every algorithm* (p. 30 of the printed manual, transcribed at manualsonline) and the independent analysis at futur3soundz | official + independent |",
        "| operators are processed OP6 → OP1 and the modulation buses accumulate, which is how two or three modulators are summed onto one carrier | Dexed's table semantics, hexter's nested sums (`op(A, x) + op(B, y)`) and the die-level description at righto.com | primary evidence |",
        "| the DX7II has the same 32 algorithms | DX7II FD/D Owner's Manual (*\u201cThe basic Voice of the new DX is almost exactly the same as that of the original DX7\u201d*) and the shared algorithm field in the voice layout; neither alone verifies the internal implementation | design and format evidence |",
        "| the 4-operator algorithms of the DX9, and later of the OPM/OPN chips, are the DX7 algorithms 1, 14, 8, 7, 5, 22, 31 and 32 | the gist \"Algorithms\", yamahadx9.com and the Synth-DIY wiki, which agree | community, three sources |",
        "| the vocabulary of the four building blocks (stacked, branch, root, carrier only) and the count of 12 distinct blocks | tinyloops, \"DX7 algorithms\" and \"algorithm building blocks\" | community |",
        "| the timbre notes (what each algorithm makes easy to program, and which instruments they suit) | FM practice, cross-checked against the 32 factory voices of ROM1A (Appendix B); **not** vendor documentation | practice + evidence |",
        "| which DX7II-only parameter lands on which operator during a DX7II → DX7 conversion | `dx7ii-to-dx7-conversion.md` describes this tool's decisions, not a Yamaha conversion standard | this repo |",
        "| the algorithm number is stored in the DX7 half of a voice "
        "(offset 110), not in the DX7II supplement | `dx7ii-sysex-format.md` §5, "
        "checked against every voice record of a DX7II all-data dump | this repo |",
        "",
        "## Appendix B — the factory ROM1A voices and their algorithms",
        "",
        "ROM1A is the cartridge Yamaha shipped with the DX7 (and the source of the",
        "factory voice names everyone knows). These are its 32 voices with the",
        "algorithm and feedback amount each one uses — evidence for the timbre notes",
        "of the sections above, not proof of universal timbre behaviour.",
        "The external listing of slot 11, E.PIANO 1, gives feedback 0, while the",
        "locally decoded ROM1A record in this table has feedback 6. That difference",
        "is explicit: source attribution is not a claim of exact agreement.",
        "",
        "| slot | voice | algorithm | feedback |",
        "| --- | --- | --- | --- |",
    ]
    for slot, name, algorithm, feedback in ROM1A_VOICES:
        out.append(f"| {slot} | {name} | {algorithm} | {feedback} |")
    out += [
        "",
        "Use `dxconvey show voice rom1a.syx --slot N --sheet` to inspect the",
        "feedback programmed in one voice. Algorithm references name the loop's",
        "routing, not a voice's feedback amount. ROM1A is a plain DX7 32-voice bank,",
        "format `0x09`. Reference lookups come from",
        "`dxconvey/algorithms.py::ROM1A_VOICES`. The table lists names and two",
        "parameters, not complete voice records. See Appendix C.",
        "",
        "## Appendix C — the links",
        "",
        "**Yamaha documentation (official)**",
        "",
        "* [Yamaha manual library, DX7 family](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en) — the DX7 Operating Manual (both the scanned and the text version used above), the DX7II FD/D Owner's Manual, the DX9 manual",
        "* [DX7II FD/D Owner's Manual (PDF)](https://usa.yamaha.com/files/download/other_assets/7/320817/DX7IIE.PDF) — voice structure, the \u201calmost exactly the same\u201d statement",
        "* [DX7 & DX9 Service Manual (PDF)](https://manuals.fdiskc.com/flat/Yamaha%20DX-7%20&%20DX-9%20Service%20Manual.pdf) — the OPS/EGS chip description: \u201cthe OPS permits combining the 6 operators in 32 different combinations\u2026 one of the 6 operators is able to feed the sine table output back to the input\u201d",
        "* [FM Legacy Converter User Guide (PDF)](https://download.yamaha.com/files/tcm:39-1223465) — a different target (MONTAGE/MODX), not a DX7 conversion specification",
        "",
        "**Software implementations and data formats**",
        "",
        "* [Dexed `source/msfa/fm_core.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/fm_core.cc) — the `algorithms[32]` table this document's data is checked against",
        "* [hexter `src/dx7_voice_render.c`](https://github.com/smbolton/hexter/blob/master/src/dx7_voice_render.c) — the same 32 algorithms written out by hand, one expression each",
        "* [DX7 MIDI data format (D. Benson)](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/sysex-format.txt) and [Dexed's copy](https://github.com/asb2m10/dexed/blob/master/doc/sysex-format.txt) — the packed 128-byte voice layout used to read ROM1A",
        "",
        "**Analysis of the hardware**",
        "",
        "* [righto.com — how the DX7 algorithms are implemented in the OPS chip](http://www.righto.com/2021/12/yamaha-dx7-chip-reverse-engineering.html) — the algorithm ROM, the modulation buses, the feedback register, and a readable reproduction of the chart",
        "* [righto.com — reverse-engineering the DX7 sound chip from die photos](http://www.righto.com/2021/11/reverse-engineering-yamaha-dx7.html) — the chip pipeline and the 32 algorithms in context",
        "",
        "**Community documentation and discussions**",
        "",
        "* [DX7 Owner's Manual, algorithms and feedback (transcribed)](https://kitchen.manualsonline.com/manuals/mfg/yamaha/dx7.html?p=29) — the algorithm chart of the printed manual and the carriers/modulators text; the feedback exception of algorithms 4 and 6 is on [the following page](https://kitchen.manualsonline.com/manuals/mfg/yamaha/dx7.html?p=30)",
        "* [futur3soundz — \u201cIt's The Algorithm\u201d](https://www.futur3soundz.com/da-blog/its-the-algorithm/) — the processing order (OP6 first), the single feedback path per algorithm and the two exceptions",
        "* [tinyloops — DX7 algorithms](https://www.tinyloops.com/doc/yamaha_dx7/algorithms.html) and [algorithm building blocks](https://www.tinyloops.com/doc/yamaha_dx7/algorithm-building-blocks.html) — the block vocabulary, the 12 building blocks, feedback as a sawtooth generator",
        "* [yamahadx9.com — DX9 algorithms](https://yamahadx9.com/DX9Algo.html), the [\u201cAlgorithms\u201d gist](https://gist.github.com/bryc/e997954473940ad97a825da4e7a496fa) and the [Synth-DIY wiki on Yamaha FM chips](https://sdiy.info/wiki/Yamaha_FM_sound_chips) — the DX9 → DX7 algorithm mapping",
        "* [DX7 voice data sheet for ROM1A slot 11 (E.PIANO 1)](https://github.com/probonopd/MiniDexed/discussions/990) — the independent parameter dump the decoding of Appendix B was checked against; the ROM1A dump itself comes from [dx7-synth-js](https://github.com/mmontag/dx7-synth-js) (`roms/ROM1A.SYX`)",
        "",
        "**This repository**",
        "",
        "* `dx7ii-sysex-format.md` — the byte level reference, including where the algorithm lives (offset 110)",
        "* `dx7ii-to-dx7-conversion.md` — the conversion rules, and what the algorithm means for them",
        "* `references.md` — the full list of sources used by the project, with the ones checked and rejected",
        "* `tests/test_algorithms.py` — the checks behind the claims above: the routing against Dexed's table, the structure of every algorithm, and the diagrams",
        "",
        "---",
        "",
        "This file is generated: `python3 -m dxconvey docs algorithms`",
        "rewrites it from `dxconvey/algorithms.py`; given a directory of dumps",
        "(`--in DIR`) the same command adds how many voices of those dumps use each",
        "algorithm. `tests/test_algorithms.py` fails when the file is out of date.",
        "",
    ]
    return "\n".join(out).rstrip() + "\n"
