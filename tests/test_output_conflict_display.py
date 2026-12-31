"""Long overwrite refusals retain exact path fields within the report width."""

from pathlib import Path

import pytest

from dxconvey.cli import _fill, _refuse_output_conflict, main
from dxconvey.convert import OutputConflictError
from dxconvey.text import REPORT_WIDTH
from test_controller_conversion import controller_source


def fields_of(message):
    fields = {}
    current = None
    indent = 0
    for line in message.splitlines()[1:-1]:
        if line.startswith("  directory: ") or line.startswith("  file: "):
            label, value = line[2:].split(": ", 1)
            current = label
            indent = len(label) + 4
            fields[label] = value
        else:
            assert current is not None and line.startswith(" " * indent)
            fields[current] += line[indent:]
    return fields


@pytest.mark.parametrize("path", [
    Path("work/output/existing-output-directory-so0wj9g_/out/mybank_1-SlowEvolvingGlassPads/voice-a_31-Glass-Bell.syx"),
    Path("folder with  repeated spaces/" + "very-long-directory-" * 12 + "/a voice.syx"),
    Path("folder/" + "x" * 82 + "  " + "y" * 100 + ".syx"),
])
def test_long_refusal_is_lossless_and_bounded(path, capsys):
    error = OutputConflictError(path)
    assert isinstance(error, FileExistsError)
    assert str(path) in str(error)  # the Python API message is unchanged
    _refuse_output_conflict(error)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert fields_of(captured.err) == {"directory": str(path.parent), "file": path.name}
    assert max(map(len, captured.err.splitlines())) <= REPORT_WIDTH
    assert "name another directory with -o OUT" in captured.err


def test_short_overwrite_refusal_keeps_the_previous_message(capsys):
    error = OutputConflictError(Path("out/voice.syx"))
    _refuse_output_conflict(error)
    assert capsys.readouterr().err == _fill(f"dxconvey: {error}") + "\n"


@pytest.mark.parametrize("kind", ("banks", "voices", "performances", "package"))
def test_long_path_refusal_preserves_existing_files_in_every_export(tmp_path, kind, capsys):
    source = controller_source(tmp_path, (51, 45, 61))
    original = source.read_bytes()
    # Exceed the report width, not Windows MAX_PATH. Avoid trailing spaces.
    out = tmp_path / "long output directory"
    while len(str(out)) <= REPORT_WIDTH:
        out /= "another directory"
    assert len(str(out)) > REPORT_WIDTH
    args = ["convert", kind, str(source), "-o", str(out)]
    assert main(args) == 0
    capsys.readouterr()
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert main(args + ["--function-params", "sysex"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    fields = fields_of(captured.err)
    refused = Path(fields["directory"]) / fields["file"]
    assert refused.is_file() and refused.is_relative_to(out)
    assert max(map(len, captured.err.splitlines())) <= REPORT_WIDTH
    assert {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()} == before
    assert source.read_bytes() == original
    assert not list(out.rglob("block-*.syx"))
