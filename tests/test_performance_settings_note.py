"""A performance's optional SysEx note names only its exported voices and blocks."""

import pytest

from dxconvey import dx7, sysex
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH
from synthetic import change_stream, message, performance, performance_source


@pytest.mark.parametrize("mode", (0, 1, 2), ids=("single", "dual", "split"))
@pytest.mark.parametrize("different", (False, True), ids=("shared", "distinct"))
@pytest.mark.parametrize("has_supplement", (False, True), ids=("unknown", "known"))
def test_parameter_change_note_counts_active_exported_voices(tmp_path, mode, different, has_supplement):
    path = performance_source(tmp_path, performance(mode=mode))
    if has_supplement:
        first = bytearray(dx7.INIT_SUPPLEMENT)
        first[9] = 51 if different else 0
        path.write_bytes(message(6, bytes(first) + dx7.INIT_SUPPLEMENT * 31) + path.read_bytes())
    original = path.read_bytes()
    out = tmp_path / "out"
    assert main(["convert", "performances", str(path), "--function-params", "sysex", "-o", str(out)]) == 0
    text = next(out.glob("*/register.txt")).read_text(encoding="utf-8")
    flat = " ".join(text.split())
    if not has_supplement:
        # unknown settings are named as such, and nothing is there to send
        assert "No DX7 function setting is known for" in flat
        assert "no parameter change file is written" in flat
        assert not list(out.rglob("block-*.syx"))
    else:
        subject = "this voice" if mode == 0 else "these two voices"
        assert f"proposed for {subject}" in flat
        if mode == 0:
            assert "these two voices" not in flat
        settings = sysex.parse(change_stream(next(out.glob("*/function-params"))))
        blocks = 2 if different and mode != 0 else 1
        assert settings.ok and len(settings.messages) == blocks * 14
        assert ("function-params/block-01.syx in this folder" if blocks == 1 else "one file per voice") in flat
        assert ("function-params/block-02.syx" in flat) == (blocks == 2)
    assert max(map(len, text.splitlines())) <= REPORT_WIDTH
    assert path.read_bytes() == original
