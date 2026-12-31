"""Performance registers draw exactly the active exported voices, then their settings."""

import pytest

from dxconvey import report
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from test_controller_conversion import controller_source


@pytest.mark.parametrize("performance_mode", (0, 1, 2), ids=("single", "dual", "split"))
@pytest.mark.parametrize("mode", ("register", "sysex", "off"))
@pytest.mark.parametrize("ranges", ((51, 45, 61), None), ids=("known", "missing-supplement"))
def test_performance_sheets_match_exported_files(tmp_path, capsys, performance_mode, mode, ranges):
    source = controller_source(tmp_path, ranges, performance_mode=performance_mode)
    original = source.read_bytes()
    out = tmp_path / "out"
    assert main(["convert", "performances", str(source), "--slot", "1",
                 "--function-params", mode, "-o", str(out)]) == 0
    if ranges is None:
        assert "no DX7II supplement · voice data unchanged" in capsys.readouterr().out
        assert "pitch EG table" not in next(out.glob("*_performances.txt")).read_text(encoding="utf-8")
    origin = "source" if ranges is None else "DX7II"
    register = next(out.glob("*/register.txt"))
    text = register.read_text(encoding="utf-8")
    assert text.count("The accompanying ACED") == int(ranges is not None)
    assert "not in DX7 voice file" not in text
    tags = ("A",) if performance_mode == 0 else ("A", "B")
    assert text.count("SOUND TYPE") == len(tags)
    assert text.count("Settings to recreate on the DX7") == (0 if mode == "off" else len(tags))
    assert "\nSettings to recreate on the DX7\n" not in text.split("VOICE A (", 1)[0]
    for index, tag in enumerate(tags, 1):
        path = next(register.parent.glob(f"voice-{tag.lower()}_*.syx"))
        converted = Bundle.from_file(path)
        assert converted.ok and len(converted.voices) == 1
        voice = converted.voices[0]
        sheet = report.render_voice(
            converted, voice, title=f"VOICE {tag} ({origin} {index}) · {voice.name}",
        )
        assert sheet in text  # all graph, timing and envelope lines from exported data
        detail = text.split(sheet, 1)[1]
        if tag == "A" and "B" in tags:
            detail = detail.split("VOICE B (", 1)[0]
        assert "What the conversion changes" in detail
        assert "Technical reference" in detail
        if mode != "off":
            assert detail.index("Settings to recreate") < detail.index("What the conversion changes")
        if mode == "sysex" and ranges is not None:
            assert "Parameter change file: function-params/block-01.syx" in detail  # shared settings keep one block
        if ranges is None:
            assert "controller ranges unknown" in " ".join(detail.split())
        else:
            assert "source pitch 51, amplitude 45, EG bias 61" in " ".join(detail.split())
    assert ("VOICE B (" in text) == (performance_mode != 0)
    assert max(map(len, text.splitlines())) <= 100
    assert source.read_bytes() == original
