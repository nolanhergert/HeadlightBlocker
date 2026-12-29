import numpy as np, pytest, shapely
from conftest import SMALL
import settings as S
from s1_lens import INNER
from s2_warp import Warp


def turned_over(net, UV):
    """How many triangles face the other way than the rest?  0 = no folds."""
    D = net.density(UV, (1, 1)); facing = D[:, 0, 0]*D[:, 1, 1]-D[:, 0, 1]*D[:, 1, 0]
    return min((facing > 1e-9).sum(), (facing < -1e-9).sum())


@pytest.mark.parametrize("seed", range(4))
def test_net_never_folds_even_with_wild_stiffness(net, seed):
    assert turned_over(net, net.solve(np.random.default_rng(seed).normal(0, 5, net.size))[0]) == 0


def test_the_fold_detector_sees_a_fold(net):
    UV = net.solve(np.zeros(net.size))[0].copy(); UV[-1] += (0.5, 0.5)
    assert turned_over(net, UV) > 0


def test_every_inner_knot_is_the_balance_of_its_neighbours(net):
    """With equal springs, a settled knot sits at the plain average of its neighbours."""
    UV = net.solve(np.zeros(net.size))[0]; knot = len(net.P)-200
    near = net.E[(net.E == knot).any(1)]; near = near[near != knot]
    assert UV[knot] == pytest.approx(UV[near].mean(0), abs=1e-9)


def test_density_of_a_plain_stretch(net):
    """If U = x/2 and V = y/4, strokes are 2 and 4 mm wide.  Checkable by hand."""
    D = net.density(net.P/(2, 4), (1, 1))
    assert 1/np.linalg.norm(D, axis=2) == pytest.approx(np.tile((2.0, 4.0), (len(D), 1)))


def test_slope_matches_finite_differences(net):
    rng = np.random.default_rng(0); z, v = rng.normal(0, 0.3, (2, net.size)); h = 1e-5
    measured = (net.loss(z+h*v, SMALL)[0]-net.loss(z-h*v, SMALL)[0])/(2*h)
    assert net.loss(z, SMALL)[1] @ v == pytest.approx(measured, rel=1e-4)


def test_inverse_undoes_the_map(net):
    m = Warp(np.zeros(net.size), SMALL, net).map
    xy = np.array([(20.0, 20.0), (25, 27), (45, 30), (30, 5)])
    assert m.inverse(m(xy)[0]) == pytest.approx(xy, abs=1e-5)


def test_finished_smooth_copy_has_no_folds_either():
    """Tutte's theorem covers the net, not its spline copy, so look at the copy every 0.1 mm."""
    m = Warp.load().map; x, y = np.meshgrid(np.arange(0, 60, 0.1), np.arange(0, 45, 0.1))
    xy = np.c_[x.ravel(), y.ravel()]; xy = xy[shapely.contains_xy(INNER.buffer(-0.2), xy)]
    facing = np.linalg.det(m(xy)[1])
    assert (facing > 0).all() or (facing < 0).all()


def test_finished_warp_is_fine_at_the_eye_and_has_room_everywhere():
    s = Warp.load().summary()
    assert s["eye"].mean() < 1.1 < 2 < s["edge"].mean()
    assert s["tightest"] > S.GAP+S.MIN_TRACE
