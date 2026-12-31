"""Documentation selection and descriptive metadata, not a release approval.

Completeness estimates describe coverage of a document's stated scope. They are not
accuracy scores, hardware validation, or permission to publish a staged tree.
"""

from __future__ import annotations

import json


PUBLIC_TOOL_DOCS = (
    "alignment.md",
    "cli.md",
    "convert-requirements.md",
    "dx7ii-to-dx7-conversion.md",
    "figures-requirements.md",
    "figures.md",
    "implementation-review.md",
    "lint.md",
    "other-tools.md",
    "peg-tables.md",
    "performance-display.md",
    "performance-sheets.md",
    "publishing.md",
    "quickstart.md",
    "recipe.md",
    "remapping-decisions.md",
    "search.md",
    "show-simplification.md",
    "sound-classification.md",
    "sound-description.md",
    "sound-taxonomy.md",
    "targets.md",
    "versioning.md",
)


def frontmatter(document_type: str, completeness: str, scope: str,
                verification: str, limitations: str) -> str:
    """Return dependency-free YAML with quoted scalar values and stable field order."""
    values = {
        "document_type": document_type,
        "completeness": completeness,
        "completeness_scope": scope,
        "verification": verification,
        "limitations": limitations,
    }
    return "---\n" + "".join(
        f"{key}: {json.dumps(value, ensure_ascii=False)}\n" for key, value in values.items()
    ) + "---\n\n"


def generated_frontmatter(name: str) -> str:
    """Metadata emitted by each generator, so regeneration cannot lose it."""
    if name == "cli":
        return frontmatter(
            "reference", "substantial", "All parser-declared commands and kinds.",
            "Generated from the parser; checked against command output.",
            "Command coverage does not establish runtime or instrument correctness.",
        )
    if name == "algorithms":
        return frontmatter(
            "reference", "substantial", "All 32 routings, with programming notes.",
            "Generated from routing declarations; topology and output have regression tests.",
            "Timbre descriptions are guidance, not measured acoustic equivalence.",
        )
    if name == "tuning":
        return frontmatter(
            "reference", "partial", "Preset identities and available published tuning values.",
            "Generated from the tuning reference data; output has regression tests.",
            "Some preset values are unpublished; target reconstruction is not verified.",
        )
    raise ValueError(f"unknown generated document: {name}")
