import numpy as np, pytest
from types import SimpleNamespace
import settings as S
import s5_cut, s6_report as r


def test_six_rectangles_never_need_more_than_eleven_scan_groups():
    rng = np.random.default_rng(0)
    for _ in range(2000):
        screen = np.zeros((40, 40), bool)
        for _ in range(6):
            a, b = np.sort(rng.integers(0, 41, (2, 2)), 1); screen[a[0]:a[1], b[0]:b[1]] = True
        assert len({row.tobytes() for row in screen if row.any()}) <= r.scan_groups(6) == 11


def test_time_constant_of_a_plain_bar_by_hand():
    """A straight bar of R squares and capacitance C settles with K = R*C/2."""
    pitch, long = 1.0, 40.0                                         # 1 mm strokes, 40 mm long
    bars = SimpleNamespace(count=(1000, 40), onto_paper=lambda g, a, t: np.c_[a, t],
                           map=SimpleNamespace(inverse=lambda uv: uv*(pitch, 1.0)),
                           position=lambda raw, g, i, t: np.full(len(t), float(i)))
    C, K = r.stroke_rc(None, bars, 0)[3]
    width = pitch-S.GAP
    assert C == pytest.approx(r.CAP*width*long, rel=0.01)
    assert K == pytest.approx(long/width*C/2, rel=0.01)


def test_capacitance_equals_electrode_area(small):
    raw = small.straight(); strokes, _ = s5_cut.cut(raw, small)
    for g in (0, 1):
        area = sum(s.area for s in strokes[g])
        assert r.stroke_rc(raw, small, g)[:, 0].sum() == pytest.approx(r.CAP*area, rel=0.05)


def test_finished_lens_works_with_the_ito_the_older_design_needed(final):
    lines, raw = final[:2]
    assert r.max_sheet_ohm(raw, lines) > 134


def test_blocking_one_lamp_does_not_black_out_the_view(final):
    lines, _, strokes, _ = final
    typical, bad_case = r.overdraw(strokes, lines)
    assert 1 < typical < 4 and bad_case < 7
