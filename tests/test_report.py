"""Instrument-level record reports distinguish requests from held data."""

import pytest

from dxconvey import dx7, envelope, report, sysex
from dxconvey.bundle import Bundle


@pytest.mark.parametrize("pan_mode", [0, 1, 2, 3])
@pytest.mark.parametrize("layer_mode", [0, 1, 2])
@pytest.mark.parametrize("flat", [False, True])
def test_pan_eg_only_draws_modes_that_apply(layer_mode, pan_mode, flat):
    record = bytearray(dx7.INIT_PERFORMANCE)
    record[0] = layer_mode
    record[20] = pan_mode
    record[23:27] = bytes([42, 75, 38, 0])
    record[27:31] = bytes([50] * 4 if flat else [61, 46, 54, 50])
    perf = dx7.decode_performance(record)
    text = "\n".join(report.pan_eg_lines(perf, hold=8.0))
    inactive = layer_mode == 0 and pan_mode != 0
    assert ("inactive in single mode" in text) == inactive
    if inactive:
        assert text == f"pan EG     inactive in single mode (pan mode {pan_mode})"
        detailed = "\n".join(report.pan_eg_lines(perf, hold=8.0, show_stored=True))
        assert "inactive in single mode" in detailed
        assert "stored levels " in detailed and "rates 42/75/38/0" in detailed
        assert "┤" not in detailed and "key up" not in detailed
    elif flat:
        assert "┤" not in text
        assert "flat: levels 50/50/50/50" in text
        assert ("the centre" in text) == (pan_mode == 0)
        assert text.startswith("level EG" if pan_mode else "pan EG")
    else:
        assert "┤" in text and "key up 8.00 s" in text


@pytest.mark.parametrize("hold", [0.1, 8.0])
def test_pan_eg_release_starts_at_supplied_key_up(hold):
    levels, rates = (61, 46, 54, 50), (42, 75, 38, 0)
    knots = report._eg_track(levels, rates, hold)
    assert knots[-2][0] == hold
    assert all(a[0] <= b[0] for a, b in zip(knots, knots[1:]))
    if hold == 8.0:
        assert knots[-3][1] == knots[-2][1] == 54
        assert report._eg_at(knots, 4.0) == 54


def test_carrier_timeline_uses_a_common_scale_and_unrounded_times():
    def run(hold, end, final=envelope.FLOOR):
        return envelope.Trace(
            (99,) * 4, (99, 99, 99, 0), 99,
            [(0, 100), (hold, 100), (end, final)], [], hold, end, final,
        )

    a = {1: run(53.5935777, 80.0236901), 2: run(53.5935777, 88.299786)}
    b = {1: run(38.566934, 42.696639), 2: run(38.566934, 48.536626)}
    lines = report._carrier_timelines([("A", "C3", a), ("B", "C5", b)])
    text = "\n".join(lines)
    assert "same scale for A and B\n\n           ↑ note-on · ↓ note-off" in text
    assert "timing A   C3 · simulated note-off at 53.59 s" in text
    assert "timing B   C5 · simulated note-off at 38.57 s" in text
    assert "80.02 s" in text and "88.30 s" in text
    assert "42.70 s" in text and "48.54 s" in text
    rulers = [line for line in lines if line.startswith("           0 ")]
    assert len(rulers) == 2 and rulers[0] == rulers[1]
    rows = [line for line in lines if line.startswith("       OP")]
    assert rows[0].index("↓") == rows[1].index("↓")
    assert rows[2].index("↓") == rows[3].index("↓")
    assert rows[0].index("↓") > rows[2].index("↓")
    assert rows[1].index("┤") > rows[0].index("┤")
    assert "╌" in text and "═" not in text and "●" not in text
    assert max(map(len, lines)) <= 76
    assert all(line == line.rstrip() for line in lines)


def test_timeline_distinguishes_early_silence_and_a_tail_that_never_ends():
    early = envelope.Trace(
        (99,) * 4, (99, 0, 0, 0), 99,
        [(0, 0), (0.01, 100), (0.05, 16), (8, 16)], [], 8, 8, 16,
    )
    always_silent = envelope.Trace(
        (99,) * 4, (0,) * 4, 0, [(0, 0), (8, 0)], [], 8, 8, 0,
    )
    infinite = envelope.trace((99,) * 4, (99,) * 4, hold=8)
    assert report._silence_at(early) == 0.05
    assert report._silence_at(always_silent) == 0
    assert report._silence_at(infinite) is None
    lines = report._carrier_timelines([
        ("A", "C4", {1: early, 2: always_silent, 3: infinite})
    ])
    rows = [line for line in lines if line.startswith("       OP")]
    assert "50 ms · silence" in rows[0] and "↓" not in rows[0]
    assert "0.0 ms · silence" in rows[1] and "↓" not in rows[1]
    assert all(line.startswith("       OP" + str(i) + " ↑") for i, line in enumerate(rows, 1))
    assert "∞" in rows[2] and "does not reach silence" in rows[2]
    assert rows[2].count("┤") == 0
    assert max(map(len, lines)) <= 76


@pytest.mark.parametrize("hold,end", [(8, 8), (0.001, 8), (0.001, 0.001)])
def test_timeline_retains_colliding_events_without_moving_the_time_scale(hold, end):
    run = envelope.Trace(
        (99,) * 4, (99, 99, 99, 0), 99,
        [(0, 100), (hold, 100), (end, envelope.FLOOR)], [], hold, end, envelope.FLOOR,
    )
    # A long second carrier makes the first events round into the same cell.
    long = envelope.Trace(
        (99,) * 4, (99, 99, 99, 0), 99,
        [(0, 100), (8, 100), (100, envelope.FLOOR)], [], 8, 100, envelope.FLOOR,
    )
    lines = report._carrier_timelines([("", "C4", {1: run, 2: long})])
    text = "\n".join(lines)
    row = next(line for line in lines if line.startswith("       OP1"))
    assert row[11] == "↑"
    assert "note-off " + envelope.format_time(hold) in " ".join(text.split())
    assert "┤" in row or "silence" in text
    assert max(map(len, lines)) <= report.VOICE_WIDTH


def test_pan_key_up_caption_survives_a_collision_with_the_end_time():
    levels, rates, hold = (71, 37, 61, 87), (3, 51, 0, 28), 53.5935777
    values, knots = report._eg_values(levels, rates, 56, hold)
    lines = report._eg_curve(values, {0: "A  0", 50: "  50", 99: "B 99"}, 56, knots=knots)
    text = "\n".join(lines)
    assert "↓ key up 53.59 s" in text and "59.03 s" in text
    assert "┴" in text
    assert all(len(line) <= 65 for line in lines)


@pytest.mark.parametrize("header", [True, False])
@pytest.mark.parametrize("stream", ["request", "dump", "request+dump", "dump+request"])
@pytest.mark.parametrize(
    "signature, size, group, label",
    [
        (b"LM  8973S_", 112, "system", "system set-up"),
        (b"LM  FKSYE_", 502, "key-scaling", "fractional key scaling"),
        (b"LM  FKSYC_", 502, "key-scaling", "fractional key scaling"),
        (b"LM  123456", 10, "other", "other"),
    ],
)
def test_report_universal_records_exclude_requests(header, stream, signature, size, group, label):
    size_bytes = bytes([size >> 7, size & 127])
    request = b"\xF0\x43\x20\x7E" + size_bytes + signature + b"\xF7"
    data = signature + bytes(size - len(signature))
    bulk = b"\xF0\x43\x00\x7E" + size_bytes + data + bytes([sysex.checksum(data), 0xF7])
    blocks = {"request": request, "dump": bulk}
    bundle = Bundle.from_bytes(b"".join(blocks[part] for part in stream.split("+")))
    assert bundle.ok
    assert report.has_records(bundle, group) == ("dump" in stream)
    rendered = report.render_records(bundle, group, header=header)
    records = rendered.partition(f"  {label.upper()}\n\n")[2] if header else rendered
    if "dump" in stream:
        assert records.count("checksum ok") == 1
        assert "dump request:" not in records
        assert f"no {label} records in this dump" not in rendered
    else:
        assert f"no {label} records in this dump" in rendered
    assert "not read:" not in rendered
    assert "no checksum" not in rendered
