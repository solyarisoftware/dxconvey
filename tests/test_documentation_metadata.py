"""Completeness describes coverage and limits, never a percentage of correctness."""

import json
from pathlib import Path

import pytest

from dxconvey.documentation import PUBLIC_TOOL_DOCS, generated_frontmatter

ROOT = Path(__file__).resolve().parents[1]

DOCUMENTS = sorted((ROOT / "docs" / "instrument").glob("*.md")) + [
    ROOT / "docs" / "tool" / name for name in PUBLIC_TOOL_DOCS
]


@pytest.mark.parametrize("path", DOCUMENTS, ids=lambda path: path.name)
def test_each_selected_source_has_descriptive_frontmatter(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    header, body = text[4:].split("\n---\n", 1)
    values = dict(line.split(": ", 1) for line in header.splitlines())
    values = {key: json.loads(value) for key, value in values.items()}
    assert set(values) == {
        "document_type", "completeness", "completeness_scope", "verification", "limitations",
    }
    assert values["document_type"] in {"guide", "reference", "design", "proposal", "historical"}
    assert values["completeness"] in {"substantial", "partial", "outline"}
    assert all(isinstance(value, str) and value.strip() for value in values.values())
    assert body.lstrip().startswith("# ")


def test_selection_covers_all_tool_documents_without_collection_or_captures():
    assert set(PUBLIC_TOOL_DOCS) == {
        path.name for path in (ROOT / "docs" / "tool").glob("*.md")
    }
    assert len(DOCUMENTS) == 43
    assert all(path.parent.name in {"tool", "instrument"} for path in DOCUMENTS)


@pytest.mark.parametrize("name", ["cli", "algorithms", "tuning"])
def test_generated_frontmatter_is_deterministic_and_not_a_release_claim(name):
    text = generated_frontmatter(name)
    assert text == generated_frontmatter(name)
    assert "completeness:" in text
    assert "limitations:" in text
    assert "%" not in text


def test_unknown_generator_does_not_get_plausible_metadata():
    with pytest.raises(ValueError, match="unknown generated document"):
        generated_frontmatter("missing")
