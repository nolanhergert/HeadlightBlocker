import numpy as np, pytest
import settings as S
from s1_lens import INNER, LEDGE, Domain, chips, mouth_strip, off_eye, want


def test_eye_region_is_an_oval_of_the_asked_size():
    across, tall = S.EYE_REACH
    assert off_eye(S.EYE+(across, 0)) == off_eye(S.EYE+(0, -tall)) == 0
    assert off_eye(S.EYE+(across+3, 0)) == pytest.approx(3)
    assert off_eye(S.EYE+(0, tall+3)) == pytest.approx(3)


def test_finest_at_the_eye_and_plain_far_away():
    assert want(S.EYE) == 1+S.FOCUS and want((58, 10)) == pytest.approx(1, abs=0.01)


def test_mouths_touch_each_other_and_have_the_asked_size():
    d = Domain()
    assert d.front == pytest.approx(S.MOUTH, rel=0.05) and d.back == pytest.approx(S.MOUTH, rel=0.05)
    assert d.point(d.front)[1] == pytest.approx(S.MOUTH_TOP, abs=0.05)
    assert d.point(0)[1] == pytest.approx(S.MOUTH_TOP-S.MOUTH, abs=0.05)
    assert mouth_strip().distance(d.area) == 0


def test_strokes_can_cover_all_of_the_visible_lens():
    assert INNER.difference(Domain().area).area < 0.01*INNER.area


def test_both_chips_fit_on_the_ledge():
    a, b = chips()
    assert a.disjoint(b) and all(LEDGE.buffer(0.01).contains(c) for c in (a, b))
