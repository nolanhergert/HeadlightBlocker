"""Stage 6: can it be driven, and how good is the result?

TIMING.  A stroke is a long thin resistor (ITO) feeding a capacitor (the liquid crystal under
it).  Its slowest point settles with time constant  R_DRIVER*C + sheet_ohm*K,  where K adds
up, piece by piece, resistance x the charge that has to pass through it (the Elmore delay).
The time available is one scan slot; that gives the highest sheet resistance that still works.

In:   design/2_warp.npz, design/4_wiggle.npz
Out:  design/6_report.txt, design/6_report.png
Run:  python s6_report.py
"""
import argparse, os
import numpy as np
from shapely.geometry import Point
from shapely.ops import unary_union
import settings as S
import s4_wiggle, s5_cut
from s1_lens import DESIGN, INNER, frame, pyplot
from s3_optics import yardstick

CAP = 8.854e-12*S.EPS_R/S.CELL_GAP*1e-6         # farad per mm2


# ------------------------------------------------------------------ driving
def scan_groups(rects=S.RECTS):
    """n rectangles make at most 2n-1 different non-blank patterns along one glass."""
    return 2*rects-1


def time_budget():
    """Longest time constant (s) that still settles within one scan slot."""
    return S.SETTLE/(S.FPS*S.SCANS_PER_FRAME*scan_groups())


def contrast_ratio(n):
    """Best possible V_on/V_off when n groups share the time (Alt and Pleshko)."""
    return float(np.sqrt((np.sqrt(n)+1)/(np.sqrt(n)-1)))


def stroke_rc(raw, lines, glass, dt=0.1):
    """[C (farad), K (farad x squares)] of every stroke, walking from the drivers to its end."""
    n, m = lines.count[glass], lines.count[1-glass]; t = np.arange(0, m, dt)
    def edge(i):
        a = np.full(len(t), float(i)) if i in (0, n) else lines.position(raw, glass, i, t)
        far = ((a/n)**S.ROUND+(t/m)**S.ROUND)**(1/S.ROUND); pull = np.maximum(far, 1)
        return lines.map.inverse(lines.onto_paper(glass, a/pull, t/pull)), far <= 1
    out, (left, on) = [], edge(0)
    for i in range(1, n+1):
        right, right_on = edge(i)
        ds = np.gradient((left+right)/2, axis=0); length = np.linalg.norm(ds, axis=1)+1e-9
        across = right-left
        width = np.abs(ds[:, 0]*across[:, 1]-ds[:, 1]*across[:, 0])/length-S.GAP
        width, length = np.maximum(width[on], 0.03), length[on]     # it ends where its left edge does
        c = CAP*width*length; beyond = c.sum()-np.cumsum(c)+c/2
        out.append((c.sum(), (length/width*beyond).sum())); left, on = right, right_on
    return np.array(out)


def max_sheet_ohm(raw, lines):
    """Highest ITO sheet resistance (ohm/sq) at which the slowest front/back pair settles."""
    a, b = (stroke_rc(raw, lines, g) for g in (0, 1))
    left = time_budget()-S.R_DRIVER*(a[:, None, 0]+b[None, :, 0])
    return float((left/(a[:, None, 1]+b[None, :, 1])).min())


# ------------------------------------------------------------------ results
def overdraw(strokes, lines, spot=2.0, n=60, seed=0):
    """Darkened area / lamp-spot area, (median, 90th percentile) over typical gaze points."""
    X, _, gaze = s4_wiggle.gaze_points(lines); out = []
    for c in X[np.random.default_rng(seed).choice(len(X), n, p=gaze)]:
        disc = Point(c).buffer(spot/2)
        a, b = (unary_union([s for s in glass if s.intersects(disc)]) for glass in strokes)
        out.append(a.intersection(b).area/disc.area)
    return float(np.median(out)), float(np.percentile(out, 90))


def results(raw, lines, strokes, gaps):
    """The numbers to compare designs by."""
    y = yardstick(); w = lines.warp.summary(); od = overdraw(strokes, lines)
    rel = lambda m: dict(ghost=m["ghost"]/y["ghost"], far=m["far"]/y["far"], ripple=m["ripple"], area=m["area"])
    return dict(square=rel(y), straight=rel(s4_wiggle.score_near_eye(lines.straight(), lines)),
                strokes=rel(s4_wiggle.score_near_eye(raw, lines)),
                match=s4_wiggle.neighbour_match(raw, lines), warp=w, overdraw=od,
                sheet_ohm=max_sheet_ohm(raw, lines), narrowest=s5_cut.narrowest_um(strokes),
                clear=1-s5_cut.dark_area(strokes).area/INNER.area, problems=s5_cut.problems(strokes, gaps))


def as_text(r, count, steps):
    row = lambda name, m: f"  {name:22s}{m['ghost']:6.2f}{m['far']:7.2f}{m['ripple']:8.1%}{m['area']:8.1%}\n"
    old = dict(ghost=0.63, far=1.39, ripple=0.041, area=0.138)      # earlier script, not in this repo
    w = r["warp"]
    return (f"CALCULATED, not measured.  Guessed inputs are marked GUESS in settings.py.\n\n"
            f"OPTICS near the eye (ghost, far: square 1 mm grid = 1)\n"
            f"  {'':22s}{'ghost':>6s}{'far':>7s}{'ripple':>8s}{'gaps':>8s}\n"
            + row("square 1 mm", r["square"])+row("old rows and columns", old)
            + row("strokes, no wiggle", r["straight"])+row("strokes", r["strokes"]) +
            f"  neighbouring wiggles match {r['match']:.2f} (1 = in step)\n\n"
            f"SIZE  {count[0]} front, {count[1]} back strokes (limit {S.LIMIT})\n"
            f"  at the eye   {w['eye'][0]:.2f} x {w['eye'][1]:.2f} mm\n"
            f"  far edge     {w['edge'][0]:.2f} x {w['edge'][1]:.2f} mm\n"
            f"  a 2 mm glare spot darkens {r['overdraw'][0]:.1f}x its area (90th pct {r['overdraw'][1]:.1f}x)\n"
            f"  crowded corner {w['crowded_mm2']:.0f} mm2 of {INNER.area:.0f}\n"
            f"  gaps that never darken {r['clear']:.1%} of the lens\n\n"
            f"DRIVE  {S.RECTS} rectangles = {scan_groups()} scan groups\n"
            f"  V_on/V_off {contrast_ratio(scan_groups()):.2f}, time budget {time_budget()*1e6:.0f} us\n"
            f"  highest usable ITO {r['sheet_ohm']:.0f} ohm/sq\n"
            f"  narrowest trace {r['narrowest']:.0f} um\n\n"
            f"problems {len(r['problems'])}    optimizer steps {steps}\n")


def draw(raw, lines, strokes, text, path):
    plt = pyplot(); fig, ax = plt.subplots(2, 2, figsize=(15, 11.5), layout="constrained")
    slow = [S.R_DRIVER*rc[:, 0]+100*rc[:, 1] for rc in (stroke_rc(raw, lines, g) for g in (0, 1))]
    im = None
    for a, glass, tau, name in zip(ax[0], strokes, slow, ("front", "back")):
        for s, t in zip(glass, tau):
            colour = plt.get_cmap("viridis")(t/max(map(max, slow))); a.fill(*s.exterior.xy, fc=colour, lw=0)
        frame(a, f"{name}: settling time constant of each stroke at 100 ohm/sq")
        im = plt.cm.ScalarMappable(plt.Normalize(0, max(map(max, slow))*1e6), "viridis")
    fig.colorbar(im, ax=ax[0], label="us")
    spot = Point(S.EYE).buffer(1.0)
    on = [[s for s in glass if s.intersects(spot)] for glass in strokes]
    for glass, colour in zip(on, ("C0", "C3")):
        for s in glass:
            ax[1, 0].fill(*s.exterior.xy, fc=colour, alpha=0.25, lw=0)
    for p in s5_cut.parts(s5_cut.dark_area(on)):
        ax[1, 0].fill(*p.exterior.xy, fc="k", lw=0)
    ax[1, 0].plot(*spot.exterior.xy, "w", lw=1)
    frame(ax[1, 0], "blocking one 2 mm lamp: strokes switched on, and what goes dark")
    ax[1, 1].axis("off"); ax[1, 1].text(0, 1, text, family="monospace", va="top", fontsize=10)
    fig.savefig(path, dpi=80); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", default=DESIGN); a = ap.parse_args()
    lines, raw, history = s4_wiggle.load(a.folder); strokes, gaps = s5_cut.cut(raw, lines)
    r = results(raw, lines, strokes, gaps)
    text = as_text(r, lines.count, int(history[-1][0]) if history else 0)
    with open(os.path.join(a.folder, "6_report.txt"), "w") as out:
        out.write(text)
    print(text); print("\n".join(r["problems"]))
    draw(raw, lines, strokes, text, os.path.join(a.folder, "6_report.png"))
