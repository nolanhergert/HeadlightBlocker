"""Stage 2: the big sweeping shape of the strokes.

Flatten the lens into a sheet of graph paper.  Every point (x, y) of the lens gets a
position (u, v) on the sheet.  Front strokes are the columns of the paper, back strokes
its rows.  Drawn back on the lens, columns and rows become sweeping curves:

        v=1 .---._                  bottom edge (v=0)  front strokes come in here
            |     `.                left edge   (u=0)  back strokes come in here
            |       \\               curved edge        the rim of the lens
          0 +--------- u=1

HOW.  Cover the lens with a net of springs.  Pin the net's edge onto the outline above
and let every inner knot settle where its springs balance.  That is one linear solve.
Changing the springs' stiffness moves the curves; an optimizer picks the stiffness.

WHY IT CANNOT FOLD.  Tutte's theorem (1963): a net pinned to a convex outline never folds
over itself, whatever the (positive) stiffness.  So a front line and a back line meet at
most once.  This covers the net itself; SmoothMap below is a close copy of it, and the
tests and stage 5 check that copy instead of assuming it.

In:   how many strokes (front, back)
Out:  design/2_warp.npz   the ~700 numbers that define the warp
      design/2_warp.png
Run:  python s2_warp.py --count 32 36        (about 1 minute)
"""
import argparse, os
from types import SimpleNamespace
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sla, shapely
from scipy.interpolate import LinearNDInterpolator
from scipy.optimize import minimize
from scipy.spatial import Delaunay, cKDTree
import settings as S
from s1_lens import DESIGN, INNER, Domain, frame, off_eye, pyplot, want

SAVED = "2_warp.npz"
RIM = 13                        # controls for how strokes spread out along the rim


class Net:
    """The spring net.  P knots, E springs (pairs of knots), T triangles.

    Knots 0 .. rim-1 lie on the rim and are pinned; the rest are free.
    Parameters z = [stiffness controls | RIM spacing controls | overall pixel size].
    """
    def __init__(self, spacing=S.MESH):
        self.dom = Domain()
        self._lay_knots(spacing)
        self._measure_triangles()
        self._stiffness_controls()
        self._rim_controls()
        self.size = self.controls.shape[1]+RIM+1

    # ---------------------------------------------------------------- setting up
    def _lay_knots(self, h):
        dom = self.dom; a, b = dom.front, dom.length-dom.back
        steps = lambda lo, hi, step: np.linspace(lo, hi, int((hi-lo)/step)+2)[:-1]
        self.along = np.r_[steps(0, a, 0.2), steps(a, b, h), steps(b, dom.length, 0.2)]
        rim = np.array([dom.point(d) for d in self.along]); self.rim = len(rim)
        i, j = np.meshgrid(np.arange(int(-3/h), int(62/h)), np.arange(int(-2/h), int(54/h)))
        X = np.c_[(i*h+(j % 2)*h/2).ravel(), (j*h*np.sqrt(3)/2).ravel()]        # triangular grid
        X = X[shapely.contains_xy(dom.area.buffer(-0.5*h), X)]
        self.P = P = np.r_[rim, X]
        T = Delaunay(P).simplices
        T = T[shapely.contains_xy(dom.area.buffer(0.02), P[T].mean(1))]
        self.E = np.unique(np.sort(np.r_[T[:, :2], T[:, 1:], T[:, ::2]], 1), axis=0)
        self.T = T[(T >= self.rim).any(1)]          # slivers along the rim say nothing: skip them

    def _measure_triangles(self):
        """Area, centre, and the matrix that turns corner values into a slope (d/dx, d/dy)."""
        p = self.P[self.T]; e1, e2 = p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]
        det = e1[:, 0]*e2[:, 1]-e1[:, 1]*e2[:, 0]
        self.area, self.centre = np.abs(det)/2, p.mean(1)
        self.slope = np.stack([np.c_[e1[:, 1]-e2[:, 1], e2[:, 1], -e1[:, 1]],
                               np.c_[e2[:, 0]-e1[:, 0], -e2[:, 0], e1[:, 0]]], 1)/det[:, None, None]

    def _stiffness_controls(self):
        """Stiffness varies smoothly over the lens, and may differ by spring direction."""
        P0, P1 = self.P[self.E[:, 0]], self.P[self.E[:, 1]]
        grid = np.stack(np.meshgrid(np.arange(-4, 65, S.STIFF_GRID), np.arange(-2, 49, S.STIFF_GRID)), -1)
        far2 = (((P0+P1)[:, None]/2-grid.reshape(-1, 2))**2).sum(-1)
        near = np.exp(-far2/(2*(0.8*S.STIFF_GRID)**2)); near /= near.sum(1, keepdims=True)
        twice = 2*np.arctan2(*(P1-P0).T[::-1])[:, None]
        self.controls = np.c_[near, near*np.cos(twice), near*np.sin(twice)]

    def _rim_controls(self):
        """Mouths: strokes evenly spaced.  Curved rim: spacing is free but keeps its order."""
        d, a, b = self.along, self.dom.front, self.dom.length-self.dom.back
        self.curved = np.where((d >= a) & (d <= b))[0]
        t, knots = (d[self.curved]-a)/(b-a), np.linspace(0, 1, RIM+1)
        self.ramps = np.array([np.interp(t, knots, np.arange(RIM+1) > j) for j in range(RIM)]).T
        self.mouths = np.c_[np.where(d < a, d/a, 0), np.where(d > b, (self.dom.length-d)/self.dom.back, 0)]

    # ---------------------------------------------------------------- forwards
    def solve(self, z):
        """Settle the net.  Returns UV, the sheet position of every knot, and the steps taken."""
        n = self.controls.shape[1]; k = SimpleNamespace()
        k.theta = self.controls @ z[:n]
        k.stiff = np.exp(2*np.tanh(k.theta/2))                      # always between e^-2 and e^2
        k.share = np.exp(z[n:n+RIM]); k.share /= k.share.sum()
        angle = self.ramps @ k.share*np.pi/2                        # 0 .. 90 degrees, only rising
        k.c, k.s = np.cos(angle).clip(1e-9), np.sin(angle).clip(1e-9)
        k.r = (k.c**S.ROUND+k.s**S.ROUND)**(-1/S.ROUND)
        UV = np.zeros((len(self.P), 2)); rim = self.rim
        UV[:rim] = self.mouths; UV[self.curved] = np.c_[k.c*k.r, k.s*k.r]
        I, J = self.E.T; w, M = k.stiff, len(self.P)
        balance = sp.csr_matrix((np.r_[w, w, -w, -w], (np.r_[I, J, I, J], np.r_[I, J, J, I])), (M, M))
        k.free, k.pinned = sla.splu(balance[rim:][:, rim:].tocsc()), balance[rim:][:, :rim]
        UV[rim:] = k.free.solve(-k.pinned @ UV[:rim])
        return UV, k

    def density(self, UV, count):
        """Strokes per mm in every triangle, as a slope: [triangle, front/back, x/y].

        Its length is 1/(stroke width); its direction points across the strokes.
        """
        return np.einsum("tdk,tkc->tcd", self.slope, UV[self.T])*np.asarray(count)[None, :, None]

    # ---------------------------------------------------------------- what we want
    def goals(self, D, size, count):
        """The wishes, as costs.  Returns {name: cost} and their slopes d/dD and d/dsize."""
        n = np.sqrt((D**2).sum(2)+1e-9)                             # strokes per mm
        cos = (D[:, 0]*D[:, 1]).sum(1)/(n[:, 0]*n[:, 1]); sin2 = 1-cos**2+1e-6
        ask = want(self.centre); w = self.area*ask**2; w = w/w.sum()        # counts pixels, not mm2
        a = self.area/INNER.area
        off = np.log(n)-np.log(ask)[:, None]-size                   # log(density / wish)
        crowd = np.maximum(S.GAP*n.sum(1)-0.8*S.CROWDED, 0)/S.CROWDED
        room = np.minimum(S.TIGHTEST, 0.95*S.MOUTH/np.asarray(count))
        tight = np.maximum(np.log(n*room), 0)
        cost = dict(pixel_size=(w[:, None]*off**2).sum(),
                    square_on=-S.SQUARE_ON*(w*np.log(sin2)).sum(),
                    crowding=S.CROWDING*(a*np.tanh(crowd)).sum(),       # crowded is crowded: levels off
                    squeezed=S.SQUEEZED*(a[:, None]*tight**2).sum(),
                    finer=-S.FINER*size)
        # slopes: first with respect to density n and to the crossing angle, then D
        dn = 2*w[:, None]*off/n + S.SQUEEZED*2*a[:, None]*tight/n
        dn += (S.CROWDING*a*(1-np.tanh(crowd)**2)*(crowd > 0)*S.GAP/S.CROWDED)[:, None]
        dcos = S.SQUARE_ON*2*w*cos/sin2
        dD = dn[:, :, None]*D/n[:, :, None]
        for g in (0, 1):
            dD[:, g] += dcos[:, None]*(D[:, 1-g]/(n[:, 0]*n[:, 1])[:, None]
                                       - (cos/n[:, g]**2)[:, None]*D[:, g])
        return cost, dD, -2*(w[:, None]*off).sum()-S.FINER

    # ---------------------------------------------------------------- backwards
    def pull_back(self, k, UV, dUV):
        """Slope of the cost with respect to the parameters, given its slope d/dUV.

        The adjoint trick: one more solve with the same balance matrix tells how the cost
        reacts to every spring at once.  test_s2_warp.py compares it to finite differences.
        """
        rim = self.rim; I, J = self.E.T
        push = np.zeros_like(UV); push[rim:] = k.free.solve(dUV[rim:])
        dstiff = -((push[I]-push[J])*(UV[I]-UV[J])).sum(1)
        dtheta = dstiff*k.stiff*(1-np.tanh(k.theta/2)**2)
        drim = (dUV[:rim]-k.pinned.T @ push[rim:])[self.curved]
        c, s, r, p = k.c, k.s, k.r, S.ROUND
        dr = -r*(s**(p-1)*c-c**(p-1)*s)/(c**p+s**p)
        dangle = drim[:, 0]*(c*dr-s*r)+drim[:, 1]*(s*dr+c*r)
        dshare = self.ramps.T @ dangle*np.pi/2
        return self.controls.T @ dtheta, k.share*(dshare-(dshare*k.share).sum())

    def loss(self, z, count):
        """Total cost and its slope: what the optimizer sees."""
        UV, k = self.solve(z)
        cost, dD, dsize = self.goals(self.density(UV, count), z[-1], count)
        dUV = np.zeros_like(UV)
        np.add.at(dUV, self.T, np.einsum("tdk,tcd->tkc", self.slope, dD*np.asarray(count)[None, :, None]))
        dstiff, dshare = self.pull_back(k, UV, dUV)
        soft = z[:-RIM-1]                                           # keep stiffness modest
        return (sum(cost.values())+1e-3*(soft**2).mean(),
                np.r_[dstiff+2e-3*soft/len(soft), dshare, dsize])

    def fit(self, count, steps=600):
        return minimize(self.loss, np.zeros(self.size), (count,), jac=True, method="L-BFGS-B",
                        options=dict(maxiter=steps, maxfun=2*steps)).x


# ------------------------------------------------------------------ a smooth copy
class SmoothMap:
    """Bicubic spline through the net, so strokes have no corners at the knots.

    Counts in strokes: U = u x (front strokes), V = v x (back strokes), so front gap line 7
    of the plain warp is simply where U = 7.
    """
    CORNER, STEP, SHAPE = np.array((-3.0, -2.0)), 0.35, (182, 138)

    def __init__(self, P, UV, count):
        self.P, self.UV = P, UV*np.asarray(count)
        B = self._basis(P)[0]; n = np.prod(self.SHAPE); ix = np.arange(n).reshape(self.SHAPE)
        rows = np.vstack([np.c_[ix[:-2].ravel(), ix[1:-1].ravel(), ix[2:].ravel()],
                          np.c_[ix[:, :-2].ravel(), ix[:, 1:-1].ravel(), ix[:, 2:].ravel()]])
        m = len(rows)                                               # a little stiffness fills the outside
        bend = sp.csr_matrix((np.tile((1., -2., 1.), m), (np.repeat(np.arange(m), 3), rows.ravel())), (m, n))
        self.coef = sla.spsolve((B.T @ B+1e-4*bend.T @ bend).tocsc(), B.T @ self.UV)
        self._guess, self._nearest = LinearNDInterpolator(self.UV, P), cKDTree(self.UV)

    def _basis(self, xy):
        """Spline weights at points, for the value and its x and y slopes."""
        t = (np.asarray(xy)-self.CORNER)/self.STEP
        k = np.clip(np.floor(t).astype(int), 0, np.array(self.SHAPE)-4); f = t-k
        w = np.stack([(1-f)**3, 3*f**3-6*f**2+4, -3*f**3+3*f**2+3*f+1, f**3], -1)/6
        g = np.stack([-(1-f)**2, 3*f**2-4*f, -3*f**2+2*f+1, f**2], -1)/2/self.STEP
        a = np.arange(4); m = len(t)
        col = ((k[:, 0, None, None]+a[:, None])*self.SHAPE[1]+k[:, 1, None, None]+a).ravel()
        row = np.repeat(np.arange(m), 16)
        mat = lambda p, q: sp.csr_matrix(((p[:, :, None]*q[:, None, :]).ravel(), (row, col)),
                                         (m, np.prod(self.SHAPE)))
        return mat(w[:, 0], w[:, 1]), mat(g[:, 0], w[:, 1]), mat(w[:, 0], g[:, 1])

    def __call__(self, xy):
        """(U, V) at points, and the slopes [point, front/back, x/y]."""
        B, Bx, By = self._basis(xy)
        return B @ self.coef, np.stack([Bx @ self.coef, By @ self.coef], 2)

    def inverse(self, uv):
        """Where on the lens is sheet position (U, V)?  Newton steps from the net's answer."""
        uv = np.asarray(uv, float); xy = self._guess(uv)
        lost = np.isnan(xy[:, 0])                   # outside the rim: start from the nearest knot
        if lost.any():
            xy[lost] = self.P[self._nearest.query(uv[lost])[1]]
        for _ in range(8):
            now, J = self(xy)
            step = np.linalg.solve(J, (uv-now)[:, :, None])[:, :, 0]
            size = np.linalg.norm(step, axis=1, keepdims=True)
            xy = xy+step*np.minimum(1, 0.3/np.maximum(size, 1e-12))
        return xy


class Warp:
    """A finished warp: what later stages need, and nothing about how it was found."""
    def __init__(self, z, count, net=None):
        assert max(count) <= S.LIMIT, "more strokes than one ST7065C has outputs"
        self.z, self.count = np.asarray(z), tuple(int(c) for c in count)
        self.net = net or Net(S.FINE_MESH)          # stiffness was found on a coarse net; re-solve finely
        self.UV = self.net.solve(self.z)[0]
        self.map = SmoothMap(self.net.P, self.UV, self.count)
        self.domain = self.net.dom.area

    def summary(self):
        """Stroke widths (front, back) in mm, crowded area, and how squarely strokes cross."""
        net = self.net; D = net.density(self.UV, self.count); n = np.linalg.norm(D, axis=2)
        seen = shapely.contains_xy(INNER, net.centre); r = off_eye(net.centre)
        crowded = S.GAP*n.sum(1) > S.CROWDED; far = seen & ~crowded & (r > 12)
        sin = np.abs(D[:, 0, 0]*D[:, 1, 1]-D[:, 0, 1]*D[:, 1, 0])/(n[:, 0]*n[:, 1])
        return dict(eye=np.median(1/n[r == 0], 0), edge=np.median(1/n[far], 0),
                    tightest=1/n[seen].max(), crowded_mm2=net.area[seen & crowded].sum(),
                    angle_p10=np.degrees(np.arcsin(np.percentile(sin[seen], 10))))

    def save(self, folder=DESIGN):
        os.makedirs(folder, exist_ok=True); np.savez(os.path.join(folder, SAVED), z=self.z, count=self.count)

    @classmethod
    def load(cls, folder=DESIGN):
        q = np.load(os.path.join(folder, SAVED)); return cls(q["z"], q["count"])


def make_warp(count, steps=600):
    return Warp(Net().fit(count, steps), count)


def draw(warp, path):
    plt = pyplot(); net, UV = warp.net, warp.UV
    n = np.linalg.norm(net.density(UV, warp.count), axis=2)
    fig, ax = plt.subplots(2, 2, figsize=(15, 11.5), layout="constrained")
    for g, colour in ((0, "C0"), (1, "C3")):
        ax[0, 0].tricontour(*net.P.T, net.T, UV[:, g]*warp.count[g], levels=np.arange(1, warp.count[g]),
                            colors=colour, linewidths=0.7)
    frame(ax[0, 0], "gap lines before any wiggle: front blue, back red")
    # the same net, flattened: this must show no folds
    ax[0, 1].triplot(*(UV*warp.count).T, net.T, lw=0.15, color="0.3")
    ax[0, 1].plot(*(UV[:net.rim]*warp.count).T, "C2", lw=2)
    ax[0, 1].set(title="the net flattened onto graph paper (no folds)", aspect="equal",
                 xlabel="U, front stroke number", ylabel="V, back stroke number")
    width = ax[1, 0].tripcolor(*net.P.T, net.T, np.sqrt(1/(n[:, 0]*n[:, 1])), vmin=0, vmax=3, cmap="viridis_r",
                               rasterized=True)
    fig.colorbar(width, ax=ax[1, 0], label="mm"); frame(ax[1, 0], "typical stroke width")
    share = ax[1, 1].tripcolor(*net.P.T, net.T, S.GAP*n.sum(1), vmin=0, vmax=0.5, cmap="magma", rasterized=True)
    fig.colorbar(share, ax=ax[1, 1], label=f"share of area that is gap (crowded = over {S.CROWDED})")
    frame(ax[1, 1], "crowding"); fig.savefig(path, dpi=80); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, nargs=2, default=(32, 36), metavar=("FRONT", "BACK"))
    ap.add_argument("--steps", type=int, default=600)
    ap.add_argument("--draw", action="store_true", help="only redraw the saved warp")
    ap.add_argument("--folder", default=DESIGN)
    a = ap.parse_args()
    warp = Warp.load(a.folder) if a.draw else make_warp(a.count, a.steps)
    if not a.draw:
        warp.save(a.folder)
    for name, value in warp.summary().items():
        print(f"{name:12s}", np.round(value, 2))
    draw(warp, os.path.join(a.folder, "2_warp.png"))
