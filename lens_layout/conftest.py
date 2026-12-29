"""Things several test files share.  The small lens keeps the general tests quick."""
import os
import pytest
from s1_lens import DESIGN

SMALL = (12, 10)            # front, back strokes


@pytest.fixture(scope="session")
def net():
    from s2_warp import Net
    return Net(0.8)


@pytest.fixture(scope="session")
def small(net):
    """Lines of a small lens with a real, briefly optimized warp."""
    from s2_warp import Warp
    from s4_wiggle import Lines
    return Lines(Warp(net.fit(SMALL, 60), SMALL, net))


@pytest.fixture(scope="session")
def design():
    """The saved design in design/: (lines, raw)."""
    if not os.path.exists(os.path.join(DESIGN, "4_wiggle.npz")):
        pytest.skip("no finished design here")
    import s4_wiggle
    return s4_wiggle.load()[:2]


@pytest.fixture(scope="session")
def final(design):
    """The same design with its polygons: (lines, raw, strokes, gaps)."""
    import s5_cut
    lines, raw = design; return (lines, raw)+tuple(s5_cut.cut(raw, lines))
