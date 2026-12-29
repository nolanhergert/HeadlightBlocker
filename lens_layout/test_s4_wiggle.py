import numpy as np, jax.numpy as jnp, pytest
import settings as S
import s4_wiggle
from s3_optics import yardstick


@pytest.mark.parametrize("size", [0.5, 5, 50])
def test_any_numbers_give_lines_that_stay_in_lane_and_are_never_steep(small, size):
    raw = small.random(1, size)
    for g in (0, 1):
        t = jnp.linspace(0, small.count[1-g], 2000)
        for i in range(1, small.count[g]):
            shift, slope = s4_wiggle.wiggle(raw[g], small.reach[g], jnp.full(2000, i), t)
            assert np.abs(shift).max() <= S.MOST+1e-6 < 0.5         # neighbours cannot touch
            assert np.abs(slope).max() <= 2*S.MOST+1e-5 < 1         # so lines cross only once


def test_slope_belongs_to_the_shift(small):
    t = jnp.linspace(2, 6, 4001); i = jnp.full(4001, 5)
    shift, slope = s4_wiggle.wiggle(small.random()[0], small.reach[0], i, t)
    measured = np.gradient(np.asarray(shift, float), 0.001)
    assert measured[5:-5] == pytest.approx(np.asarray(slope)[5:-5], abs=0.02)


def test_optimizing_helps(small):
    """A few steps from a random start must lower the loss, averaged over the same windows."""
    raw = small.random(); ref = yardstick(s4_wiggle.FAST); X, p, _ = s4_wiggle.gaze_points(small)
    where = X[np.random.default_rng(9).choice(len(X), 12, p=p)]
    total = lambda r: np.mean([s4_wiggle.loss(r, small, jnp.array(c, jnp.float32), ref) for c in where])
    *_, (_, better, _) = s4_wiggle.optimize(raw, small, 300)
    assert total(better) < 0.97*total(raw)


def test_saving_and_loading_changes_nothing(small, tmp_path):
    raw = small.random(); small.warp.save(tmp_path); s4_wiggle.save(raw, [[5, 1.0]], tmp_path)
    _, again, history = s4_wiggle.load(tmp_path)
    assert all(np.array_equal(a, b) for a, b in zip(raw, again)) and history == [[5, 1.0]]


def test_finished_wiggle_beats_the_straight_lines(design):
    lines, raw = design
    a, b = s4_wiggle.score_near_eye(raw, lines), s4_wiggle.score_near_eye(lines.straight(), lines)
    assert a["ghost"] < 0.55*yardstick()["ghost"] and a["ghost"] < 0.6*b["ghost"] and a["ripple"] < b["ripple"]
    assert a["far"] < 1.1*yardstick()["far"]
    assert abs(s4_wiggle.neighbour_match(raw, lines)) < 0.3


def test_quick_resolution_ranks_like_the_fine_one(design):
    """The optimizer searches with FAST; relative to the square grid it must agree with FINE."""
    lines, raw = design
    a, b = (s4_wiggle.score_near_eye(raw, lines, o) for o in (s4_wiggle.FAST, s4_wiggle.FINE))
    for k in ("ghost", "far"):
        assert a[k]/yardstick(s4_wiggle.FAST)[k] == pytest.approx(b[k]/yardstick()[k], rel=0.12)
