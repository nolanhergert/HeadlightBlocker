import numpy as np, jax.numpy as jnp, pytest, shapely
from shapely import affinity
from shapely.geometry import LineString, box
from shapely.ops import unary_union
import settings as S
import s5_cut
from s1_lens import INNER, OUTLINE
from s3_optics import FAST
from s4_wiggle import gap_pictures


@pytest.mark.parametrize("size", [0, 1, 50])
def test_any_wiggle_cuts_into_a_working_lens(small, size):
    strokes, gaps = s5_cut.cut(small.random(2, size), small)
    assert tuple(map(len, strokes)) == small.count and s5_cut.problems(strokes, gaps) == []


def test_checks_notice_broken_lenses(small):
    strokes, gaps = s5_cut.cut(small.straight(), small); front, back = strokes
    found = lambda f, g=gaps: " ".join(s5_cut.problems((f, back), g))
    assert "closer than the gap" in found([affinity.translate(front[0], 0.02, 0.02)]+front[1:])
    assert "does not reach the drivers" in found([affinity.translate(front[0], 3, 0)]+front[1:])
    there_and_back = LineString([(10, 20), (40, 20), (40, 21), (10, 21)])
    assert "cross more than once" in found(front, ([there_and_back], [LineString([(25, 10), (25, 30)])]))


def test_thin_finder_sees_a_40_um_neck():
    y = S.MOUTH_TOP-2; left = OUTLINE.buffer(S.STUB).intersection(LineString([(-9, y), (20, y)])).bounds[0]
    neck = unary_union([box(left, y, 3, y+1), box(3, y+0.4, 4, y+0.44), box(4, y, 7, y+1)])
    assert s5_cut.too_thin([neck], 0.030) == [] and s5_cut.too_thin([neck], 0.050) == [0]


def test_optimizer_and_fab_see_the_same_lens(small):
    """Stage 4's soft pictures and the final polygons must agree about what is a gap."""
    raw, centre = small.random(), (30.0, 20.0); strokes, _ = s5_cut.cut(raw, small)
    x, y = np.meshgrid(centre[0]+FAST.grid, centre[1]+FAST.grid)
    for picture, glass in zip(gap_pictures(raw, small, jnp.array(centre), FAST)[:2], strokes):
        real = ~shapely.contains_xy(unary_union(glass), x, y)
        assert (np.asarray(picture > 0.5) != real).mean() < 0.01


def test_finished_lens_has_no_problems(final):
    _, _, strokes, gaps = final
    assert s5_cut.problems(strokes, gaps) == [] and s5_cut.most_crossings(gaps) == 1


def test_finished_lens_darkens_everywhere_except_the_gaps(final):
    clear = INNER.difference(s5_cut.dark_area(final[2]))
    assert clear.area < 0.12*INNER.area
    assert clear.buffer(-S.GAP).area < 0.001*INNER.area             # no clear patch wider than 2 gaps
