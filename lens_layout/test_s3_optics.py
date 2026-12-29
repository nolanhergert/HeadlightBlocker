import numpy as np, jax, jax.numpy as jnp, pytest
import settings as S
from s3_optics import FAST, FINE, soft_gap, square_grid, yardstick


def test_plain_glass_does_nothing():
    blank = jnp.zeros((len(FAST.grid),)*2); m = FAST.metrics(blank, blank)
    assert m["ghost"] < 1e-9 and m["far"] < 1e-9 and m["ripple"] < 1e-3 and m["area"] == 0


def test_ghosts_sit_where_the_grating_formula_puts_them():
    """Lines 1 mm apart send green light to multiples of 0.55 um / 1 mm = 0.55 mrad."""
    light = np.asarray(FINE.scatter(*square_grid(FINE)))[0]; a = FINE.angle
    look = lambda mrad: light[np.argmin(np.abs(a-mrad))]
    for order in (3, 4, 5):
        assert look(0.55*order) > 1.2*look(0.55*(order+0.5))


def test_gap_share_of_the_square_grid():
    """Two sets of 50 um gaps, 1 mm apart: 5% + 5% - overlap = 9.75%."""
    assert yardstick()["area"] == pytest.approx(0.0975, abs=0.003)


def test_blur_of_the_square_grid_by_hand():
    """What share of a 2 mm disk is gap?  Lines are 0.05 mm wide, 1 mm apart; the disk is pi mm2.

    Centred on a pixel:    four lines of 1.73 mm          -> 4*1.73*0.05/pi         = 11.0%
    Centred on a crossing: two lines of 2 mm, plus four that graze the edge, 0.0075 mm2 each
                                                          -> (2*2*0.05+0.030)/pi    =  7.3%
    """
    front, _ = square_grid(FINE); gap = np.maximum(front, front.T); g = FINE.grid
    seen = np.fft.irfft2(np.fft.rfft2(gap)*FINE.disk, s=gap.shape)
    at = lambda x: seen[np.argmin(np.abs(g-x)), np.argmin(np.abs(g-x))]
    assert at(0) == pytest.approx(0.073, abs=0.003)                 # square_grid has a crossing at 0
    assert at(0.5) == pytest.approx(0.110-0.003, abs=0.003)         # minus four small overlaps


def test_soft_edge_has_a_usable_slope_far_from_the_gap():
    """A naive formula gives nan here, and the optimizer would silently stand still."""
    slope = jax.grad(lambda d: soft_gap(d, FAST.dx))
    assert float(slope(50.0)) == 0 and float(slope(S.GAP/2)) < 0
