"""Stage 1: the lens, where strokes come in, and how fine we want the pixels where.

In:   lens_outline.csv, lens_ledge.csv (mm; the bridge of the nose is top left)
Out:  design/1_lens.png
Run:  python s1_lens.py
"""
import os
import numpy as np, shapely
from shapely.geometry import LineString, Point, Polygon, box
import settings as S

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.join(HERE, "design")


def load_shape(name):
    return Polygon(np.loadtxt(os.path.join(HERE, name), delimiter=","))


OUTLINE = load_shape("lens_outline.csv")
LEDGE = load_shape("lens_ledge.csv")            # glass beside the lens that carries the chips
INNER = OUTLINE.buffer(-S.EDGE)                 # the part you see through


def off_eye(xy):
    """Distance outside the eye region (an oval); 0 anywhere inside it."""
    d = np.asarray(xy)-S.EYE; across, tall = S.EYE_REACH
    beside = np.maximum(np.abs(d[..., 0])-(across-tall), 0)
    return np.maximum(np.hypot(beside, d[..., 1])-tall, 0)


def want(xy):
    """Relative stroke density we ask for: 1 far away, 1+FOCUS all over the eye region."""
    return 1+S.FOCUS*np.exp(-off_eye(xy)**2/(2*S.FOCUS_SIZE**2))


class Domain:
    """The area to fill with strokes: the lens plus a sliver of ledge.

    Its rim is measured clockwise from the point between the two mouths:
        0 .. front                  front strokes come in here
        front .. length-back        the visible rim of the lens
        length-back .. length       back strokes come in here
    """
    def __init__(self):
        top, low = S.MOUTH_TOP, S.MOUTH_TOP-2*S.MOUTH
        wide = OUTLINE.buffer(S.STUB)                               # its left edge is the mouth
        sliver = wide.intersection(box(-9, low, 3, top))
        blend = INNER.union(sliver).buffer(3).buffer(-3)            # no notch beside the ledge
        allowed = OUTLINE.buffer(0.02).union(sliver)
        self.area = blend.intersection(allowed).buffer(-0.05).buffer(0.05)

        self.ring = self.area.exterior
        if shapely.is_ccw(self.ring):
            self.ring = LineString(list(self.ring.coords)[::-1])
        def along(y):
            """Position on the rim of the mouth point at height y."""
            left = wide.intersection(LineString([(-9, y), (20, y)])).bounds[0]
            return self.ring.project(Point(left, y))
        self.length, self.start = self.ring.length, along(top-S.MOUTH)
        self.front = (along(top)-self.start) % self.length
        self.back = (self.start-along(low)) % self.length

    def point(self, d):
        """(x, y) at distance d along the rim."""
        return np.array(self.ring.interpolate((self.start+d) % self.length).coords[0])


def mouth_strip():
    """A thin strip on the ledge that every finished stroke has to touch."""
    band = OUTLINE.buffer(S.STUB+0.1).difference(OUTLINE.buffer(S.STUB-0.1))
    return band.intersection(box(-9, S.MOUTH_TOP-2*S.MOUTH-0.3, 9, S.MOUTH_TOP+0.3))


def chips():
    """Two bare dies standing on the ledge.  Room check only: no pads are drawn."""
    return [box(-1.72, y, -1.72+S.CHIP[1], y+S.CHIP[0]) for y in (34.15, 36.65)]


# ------------------------------------------------------------------ pictures
def pyplot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def eye_region():
    across = S.EYE_REACH[0]-S.EYE_REACH[1]
    return LineString([S.EYE-(across, 0), S.EYE+(across, 0)]).buffer(S.EYE_REACH[1])


def frame(ax, title):
    """Lens, ledge, chips and eye region: the backdrop of every stage's picture."""
    ax.plot(*OUTLINE.exterior.xy, "k", lw=1); ax.plot(*LEDGE.exterior.xy, "0.5", lw=0.8)
    ax.plot(*eye_region().exterior.xy, "k--", lw=1)
    for c in chips():
        ax.fill(*c.exterior.xy, fc="0.25", lw=0)
    ax.set(title=title, aspect="equal", xlim=(-3, 61), ylim=(-2, 46))


def draw(path):
    plt = pyplot(); dom = Domain()
    fig, ax = plt.subplots(1, 2, figsize=(15, 5.8), layout="constrained")
    for lo, hi, colour, name in ((0, dom.front, "C0", "front strokes come in"),
                                 (dom.length-dom.back, dom.length, "C3", "back strokes come in"),
                                 (dom.front, dom.length-dom.back, "C2", "rim")):
        ax[0].plot(*np.array([dom.point(d) for d in np.linspace(lo, hi, 300)]).T, colour, lw=3, label=name)
    ax[0].legend(loc="lower left"); frame(ax[0], "area to fill (dashed = eye region, dark = chips)")
    x, y = np.meshgrid(np.arange(0, 60, 0.25), np.arange(0, 45, 0.25)); xy = np.stack([x, y], -1)
    inside = shapely.contains_xy(INNER, x, y)
    im = ax[1].pcolormesh(x, y, np.where(inside, want(xy), np.nan), cmap="viridis", rasterized=True)
    fig.colorbar(im, ax=ax[1], label="wanted strokes per mm, relative to the far edge")
    frame(ax[1], "how fine we want it")
    os.makedirs(os.path.dirname(path), exist_ok=True); fig.savefig(path, dpi=80); plt.close(fig)


if __name__ == "__main__":
    draw(os.path.join(DESIGN, "1_lens.png")); dom = Domain()
    print(f"visible lens {INNER.area:.0f} mm2, mouths {dom.front:.1f} + {dom.back:.1f} mm of rim")
