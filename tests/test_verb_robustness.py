"""No input makes the tool a traceback, and a refusal writes nothing.

Numbers are validated at the edge, with a sentence and exit 2 — a traceback is a
defect — and a file that was read and holds nothing is exit 1, a report.
This module is the defensive half: partial and malformed dumps are
exercised on purpose, as **cases**, never as the main workflow — a DX7II All-Data dump
that lost a block is not what a reader has, and a tool that answers it with a stack trace
would be unusable exactly when they need it.

The matrix is every verb on every shape of unusable file. A cell may not:
raise, exit with anything but 0/1/2, print a traceback, write into the output directory
when it refuses, or change one byte of its input.
"""

import io
import contextlib

import pytest

from dxconvey import dx7
from dxconvey.cli import main

from synthetic import message, performance_bank, performance_edit_buffer, voice_bank


def blobs() -> dict[str, bytes]:
    """Twelve ways a file can be unusable, each one a case a reader can meet."""
    good = message(9, dx7.INIT_VOICE * 32)
    return {
        "empty": b"",
        "garbage": b"not sysex at all",
        "f0_only": b"\xf0",
        "truncated": good[:-40],
        "bad_checksum": good[:-2] + bytes([good[-2] ^ 0x01, 0xF7]),
        "high_bit": message(9, bytes([200]) + dx7.INIT_VOICE[1:] + dx7.INIT_VOICE * 31),
        "performance_only": performance_bank(),
        "edit_buffer_only": performance_edit_buffer(),
        "two_voices": voice_bank(["A", "B"]),
        "four_operator": bytes([0xF0, 0x43, 0x00, 0x04, 0x20, 0x00]) + bytes(4096)
                         + bytes([0, 0xF7]),
        "zeros": bytes(2000),
        "unterminated": b"\xf0" + bytes(5000) + b"\xf7"[:-1],
    }


VERBS = (
    ("show", "summary"), ("show", "all"), ("show", "voice"), ("show", "performance"),
    ("show", "portability"), ("show", "sysex"), ("show", "counts"),
    ("convert", "banks"), ("convert", "voices"), ("convert", "performances"),
    ("convert", "package"),
    ("recipe", "dexed"), ("recipe", "ops7"),
)


def command(verb: tuple[str, str], path, out) -> list[str]:
    """One case: the same file, the same verb, every kind."""
    name, kind = verb
    if name == "convert":
        return ["convert", kind, str(path), "-o", str(out)]
    return ["show", kind, str(path)] if name == "show" else [name, kind, str(path)]


@pytest.mark.parametrize("verb", VERBS, ids=lambda v: " ".join(v))
@pytest.mark.parametrize("shape", sorted(blobs()), ids=sorted(blobs()))
def test_no_unusable_file_becomes_a_traceback(tmp_path, verb, shape):
    path = tmp_path / f"{shape}.syx"
    path.write_bytes(blobs()[shape])
    original = path.read_bytes()
    out = tmp_path / "out"
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            code = main(command(verb, path, out))
        except SystemExit as asked:  # argparse's own exit, still a contract code
            code = asked.code
    assert code in (0, 1, 2), (verb, shape, code)
    assert "Traceback" not in stdout.getvalue() + stderr.getvalue(), (verb, shape)
    if code != 0:
        assert not out.exists() or not any(out.iterdir()), "a refusal wrote output"
        assert stderr.getvalue().strip(), (verb, shape)
    assert path.read_bytes() == original, "the input was modified"


def test_a_machine_the_tool_does_not_read_is_named(tmp_path, capsys):
    """A four-operator bank is a real Yamaha block, and not one this tool decodes.

    Exit 1 with the reason — the file was read, the answer is "not this machine", and
    an empty table would be an answer nobody gave. A small bank or an edit buffer, by
    contrast, *is* readable: two programmed voices and one performance are dumps like
    any other, and `show all` answers them with exit 0.
    """
    path = tmp_path / "four_operator.syx"
    path.write_bytes(blobs()["four_operator"])
    assert main(["show", "all", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "4-operator voice bank" in captured.err
    for shape in ("two_voices", "edit_buffer_only"):
        path.write_bytes(blobs()[shape])
        assert main(["show", "all", str(path)]) == 0, shape
        assert capsys.readouterr().out.strip(), shape


def test_an_unusable_output_path_is_a_sentence_and_not_a_traceback(tmp_path, capsys):
    """`-o` at an existing file, and a destination under a file: exit 2, one sentence."""
    source = tmp_path / "bank.syx"
    source.write_bytes(blobs()["two_voices"])
    occupied = tmp_path / "occupied"
    occupied.write_text("not a directory")
    for out in (occupied, occupied / "below"):
        code = main(["convert", "banks", str(source), "-o", str(out)])
        captured = capsys.readouterr()
        assert code == 2, out
        assert "Traceback" not in captured.err
        assert captured.err.strip()
    assert source.read_bytes() == blobs()["two_voices"]
