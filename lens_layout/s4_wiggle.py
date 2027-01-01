"""Stage 4: give every gap line its own small wiggle, so the pattern stops repeating.

On the graph paper of stage 2 a gap line is almost straight:
    front line i:   U = i + wiggle_i(V)          back line j:   V = j + wiggle_j(U)

Two rules hold for ANY numbers the optimizer tries, because of how `wiggle` is built:
  * neighbours cannot touch     a line moves less than half the way to its neighbour
  * one crossing at most        both wiggles have slope under 0.9; to meet twice, the two
                                slopes would have to multiply to 1 or more

The optimizer looks through one random pupil-sized window at a time, mostly near the eye,
scores it with stage 3, and nudges the lines it saw (Adam, a form of gradient descent).

In:   design/2_warp.npz
Out:  design/4_wiggle.npz    control points of every line, and the score along the way
      design/4_wiggle.png
Run:  python s4_wiggle.py --steps 12000      (about 6 minutes; --resume continues)
"""
import argparse, os
import numpy as np, jax, jax.numpy as jnp, shapely
import settings as S
from s1_lens import DESIGN, INNER, frame, off_eye, pyplot
from s2_warp import SmoothMap, Warp
from s3_optics import FAST, FINE, show_scatter, soft_gap, yardstick

SAVED = "4_wiggle.npz"


class Lines:
    """The warp plus, for each line, how far it may move where (`reach`, in strokes)."""
    def __init__(self, warp):
        self.warp, self.map, self.count = warp, warp.map, warp.count
        self.coef = jnp.array(self.map.coef.reshape(*self.map.SHAPE, 2), jnp.float32)
        self.reach = tuple(jnp.array(self._reach(g), jnp.float32) for g in (0, 1))

    def onto_paper(self, glass, across, along):
        """(U, V) from positions across and along the strokes of one glass."""
        return np.c_[across, along] if glass == 0 else np.c_[along, across]

    def _reach(self, glass):
        """[line, control point]: limited by the narrowest stroke nearby and by steepness."""
        n, m = self.count[glass], self.count[1-glass]
        i, k = np.meshgrid(np.arange(0, n+1), np.arange(-2, m+3), indexing="ij")
        i, k = i.ravel()/n, np.clip(k, 0, m).ravel()/m
        outside = np.maximum((i**S.ROUND+k**S.ROUND)**(1/S.ROUND), 1)       # pull back onto the rim
        J = self.map(self.map.inverse(self.onto_paper(glass, i/outside*n, k/outside*m)))[1]
        mm = 1/np.linalg.norm(J, axis=2).reshape(n+1, m+5, 2)
        width, step = mm[..., glass], mm[..., 1-glass]
        pad = np.pad(width, 1, "edge"); r, c = pad.shape
        width = np.min([pad[1+a:r-1+a, 1+b:c-1+b] for a in (-1, 0, 1) for b in (-1, 0, 1)], axis=0)
        room = (1-(S.GAP+S.MIN_STRIP)/width)/2
        return np.clip(np.minimum(room, S.STEEPEST/2*step/width), 0, S.MOST)

    def straight(self):
        return [jnp.zeros_like(r) for r in self.reach]

    def random(self, seed=S.STYLE_SEED, size=S.STYLE):
        rng = np.random.default_rng(seed)
        return [jnp.array(rng.normal(0, size, r.shape), jnp.float32) for r in self.reach]

    def position(self, raw, glass, i, t):
        """Where line i is (in strokes) at positions t along it.  Plain numpy, for stages 5 and 6."""
        t = np.asarray(t); i = np.broadcast_to(i, t.shape)
        return i+np.asarray(wiggle(raw[glass], self.reach[glass], jnp.array(i), jnp.array(t))[0])


def wiggle(raw, reach, i, t):
    """Shift of line i at position t along it, and its slope.

    One control point per stroke crossed, each held inside its reach by tanh, joined by a
    quadratic B-spline.  That curve is an average of its control points, so it stays within
    MOST; and its slope is a difference of two neighbours, so it stays within 2 MOST = 0.9.
    """
    i = jnp.clip(i, 0, raw.shape[0]-1); s = jnp.clip(t+1.5, 0, raw.shape[1]-3.001)
    k = jnp.floor(s).astype(int); q = s-k
    c = [reach[i, k+a]*jnp.tanh(raw[i, k+a]) for a in (0, 1, 2)]
    shift = c[0]*(1-q)**2/2 + c[1]*(0.5+q*(1-q)) + c[2]*q**2/2
    return shift, (c[1]-c[0])*(1-q) + (c[2]-c[1])*q


# ------------------------------------------------------------------ what one window looks like
def paper_position(coef, x, y):
    """(U, V) and slopes on a grid of points: SmoothMap again, in a form jax can speed up."""
    def along(p, corner):
        t = (p-corner)/SmoothMap.STEP; k = jnp.floor(t).astype(int); q = t-k
        w = jnp.stack([(1-q)**3, 3*q**3-6*q**2+4, -3*q**3+3*q**2+3*q+1, q**3])/6
        g = jnp.stack([-(1-q)**2, 3*q**2-4*q, -3*q**2+2*q+1, q**2])/2/SmoothMap.STEP
        return k+jnp.arange(4)[:, None], w, g
    (kx, wx, gx), (ky, wy, gy) = along(x, SmoothMap.CORNER[0]), along(y, SmoothMap.CORNER[1])
    c = coef[kx[:, :, None, None], ky[None, None]]                  # [4, nx, 4, ny, 2]
    mix = lambda a, b: jnp.einsum("ax,by,axbyc->yxc", a, b, c, optimize="optimal")
    return mix(wx, wy), mix(gx, wy), mix(wx, gy)


def gap_pictures(raw, lines, centre, o=FINE):
    """Front and back gap pictures for stage 3, and the lines' mean squared slope."""
    UV, Ux, Uy = paper_position(lines.coef, centre[0]+jnp.array(o.grid), centre[1]+jnp.array(o.grid))
    out, bend = [], 0
    for g in (0, 1):
        across, along = UV[..., g], UV[..., 1-g]
        nearest, picture = jnp.round(across).astype(int), 0
        for i in (nearest-1, nearest, nearest+1):
            shift, slope = wiggle(raw[g], lines.reach[g], i, along)
            gx = Ux[..., g]-slope*Ux[..., 1-g]; gy = Uy[..., g]-slope*Uy[..., 1-g]
            mm = jnp.abs(across-i-shift)/jnp.sqrt(gx**2+gy**2)      # strokes away -> mm away
            real = (i > 0) & (i < lines.count[g])                   # lines 0 and n are the rim
            picture += real*soft_gap(mm, o.dx); bend += (slope**2).mean()/6
        out.append(jnp.clip(picture, 0, 1))
    return out[0], out[1], bend


def look(raw, lines, centre, o=FINE):
    """Stage 3's numbers for a pupil centred there."""
    front, back, bend = gap_pictures(raw, lines, centre, o)
    return dict(o.metrics(front, back), bend=bend)


def score_near_eye(raw, lines, o=FINE):
    """Average over 3 x 3 pupil positions that span the eye region."""
    one = jax.jit(lambda r, c: look(r, lines, c, o))
    ms = [one(raw, jnp.array(S.EYE+(dx, dy), jnp.float32)) for dx in (-6, 0, 6) for dy in (-3, 0, 3)]
    return {k: float(np.mean([m[k] for m in ms])) for k in ms[0]}


def neighbour_match(raw, lines):
    """Correlation of neighbouring lines' wiggles near the eye; 1 = in step, 0 = unrelated."""
    out = []
    for g in (0, 1):
        uv = lines.map([S.EYE])[0][0]; t = np.linspace(uv[1-g]-7, uv[1-g]+7, 300)
        W = [lines.position(raw, g, i, t)-i for i in range(int(uv[g])-7, int(uv[g])+8)]
        out += [np.corrcoef(a, b)[0, 1] for a, b in zip(W[:-1], W[1:])]
    return float(np.mean(out))


# ------------------------------------------------------------------ the optimizer
def gaze_points(lines):
    """Window centres, how often to practise there, and how often a wearer looks there."""
    X = np.stack(np.meshgrid(np.arange(0, 60, 0.25), np.arange(0, 45, 0.25)), -1).reshape(-1, 2)
    X = X[shapely.contains_xy(INNER.buffer(-S.PUPIL/2-0.1), X)]
    X = X[S.GAP*np.linalg.norm(lines.map(X)[1], axis=2).sum(1) < S.CROWDED]
    gaze = np.exp(-off_eye(X)**2/(2*S.GAZE_SIGMA**2)); gaze /= gaze.sum()
    return X, 0.75*gaze+0.25/len(X), gaze


def loss(raw, lines, centre, ref):
    """Weighted sum of stage 3's numbers, each relative to the square grid (ripple: to 10%)."""
    m = look(raw, lines, centre, FAST)
    unit = dict(ghost=ref["ghost"], far=ref["far"], area=ref["area"], ripple=0.10, bend=1.0)
    return sum(w*m[k]/unit[k] for k, w in S.WEIGHTS.items())


def optimize(raw, lines, steps, seed=0, rate=0.05):
    """Yields (step, raw, mean loss) every 500 steps.  Lines outside the window stay put."""
    rng = np.random.default_rng(seed); X, p, _ = gaze_points(lines); ref = yardstick(FAST)
    slope = jax.jit(jax.value_and_grad(lambda r, c: loss(r, lines, c, ref)))
    @jax.jit
    def adam(q, d, m, v, t, lr):
        on = jnp.abs(d) > 0.003*jnp.abs(d).max(); t = t+on          # t counts each point's own steps
        m = jnp.where(on, 0.9*m+0.1*d, m); v = jnp.where(on, 0.99*v+0.01*d*d, v)
        step = m/(1-0.9**t+1e-9)/(jnp.sqrt(v/(1-0.99**t+1e-9))+1e-8)
        return jnp.clip(q-lr*jnp.where(on, step, 0), -3, 3), m, v, t
    raw = list(raw); memory = [[jnp.zeros_like(r)]*3 for r in raw]; seen = []
    for i in range(1, steps+1):
        value, d = slope(raw, jnp.array(X[rng.choice(len(X), p=p)], jnp.float32)); seen.append(value)
        for g in (0, 1):
            raw[g], *memory[g] = adam(raw[g], d[g], *memory[g], rate*(1-0.8*i/steps))
        if i % 500 == 0 or i == steps:
            mean = float(np.mean(seen)); seen = []
            if not np.isfinite(mean+sum(float(jnp.abs(x).sum()) for x in d)):
                raise FloatingPointError("the loss or its slope is not a number")
            yield i, raw, mean


# ------------------------------------------------------------------ files and pictures
def save(raw, history, folder=DESIGN):
    """history: [[steps so far, mean loss], ...]"""
    np.savez(os.path.join(folder, SAVED), front=raw[0], back=raw[1], history=np.array(history).reshape(-1, 2))


def load(folder=DESIGN):
    """(lines, raw, history) of the design in `folder`."""
    with np.load(os.path.join(folder, SAVED)) as q:
        raw, history = [jnp.array(q["front"]), jnp.array(q["back"])], q["history"].tolist()
    return Lines(Warp.load(folder)), raw, history


def draw(raw, lines, history, path):
    plt = pyplot(); fig, ax = plt.subplots(2, 3, figsize=(17, 11), layout="constrained")
    half = S.PUPIL/2; centre = jnp.array(S.EYE, jnp.float32)
    for row, r, name in ((0, lines.straight(), "before"), (1, raw, "after")):
        for g, colour in ((0, "C0"), (1, "C3")):
            for i in range(1, lines.count[g]):
                t = np.linspace(0, lines.count[1-g], 500); a = lines.position(r, g, i, t)
                keep = (a/lines.count[g])**S.ROUND+(t/lines.count[1-g])**S.ROUND <= 1
                ax[row, 0].plot(*lines.onto_paper(g, a[keep], t[keep]).T, colour, lw=0.6)
        ax[row, 0].set(title=f"{name}: gap lines on graph paper", aspect="equal", xlabel="U", ylabel="V")
        front, back, _ = gap_pictures(r, lines, centre); m = score_near_eye(r, lines); y = yardstick()
        ax[row, 1].imshow(np.maximum(front, back)*FINE.pupil, cmap="gray_r", origin="lower",
                          extent=[S.EYE[0]-half, S.EYE[0]+half, S.EYE[1]-half, S.EYE[1]+half])
        ax[row, 1].set(title=f"{name}: through the pupil at the eye point", xlabel="mm")
        show_scatter(ax[row, 2], FINE.scatter(front, back))
        ax[row, 2].set_title(f"{name}: ghost {m['ghost']/y['ghost']:.2f}, far {m['far']/y['far']:.2f} "
                             f"(square grid = 1), ripple {m['ripple']:.1%}")
    fig.savefig(path, dpi=75); plt.close(fig)
    if len(history) > 1:
        fig, a = plt.subplots(figsize=(6, 3.5), layout="constrained")
        a.plot(*np.array(history).T, ".-"); a.set(xlabel="step", ylabel="mean loss", title="stage 4 progress")
        fig.savefig(path.replace(".png", "_progress.png"), dpi=80); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", type=int, default=12000)
    ap.add_argument("--resume", action="store_true", help="continue from the saved wiggle")
    ap.add_argument("--draw", action="store_true", help="only redraw the saved wiggle")
    ap.add_argument("--folder", default=DESIGN)
    a = ap.parse_args()
    if a.resume or a.draw:
        lines, raw, history = load(a.folder)
    else:
        lines = Lines(Warp.load(a.folder)); raw, history = lines.random(), []
    done = int(history[-1][0]) if history else 0
    if not a.draw:
        for i, raw, value in optimize(raw, lines, a.steps, seed=done):
            history.append([done+i, value]); save(raw, history, a.folder); print(done+i, round(value, 3), flush=True)
    draw(raw, lines, history, os.path.join(a.folder, "4_wiggle.png"))
