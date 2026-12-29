"""Stage 5: cut the real electrode shapes, then try to find something wrong with them.

Everything up to here worked with lines and formulas.  This stage makes the polygons the fab
would get, and tests those, without trusting the guarantees of stages 2 and 4.

In:   design/2_warp.npz, design/4_wiggle.npz
Out:  design/5_strokes.png
      design/5_strokes.gds    layers: 0 lens, 1 front ITO, 2 back ITO, 3 ledge; datatype = stroke
Run:  python s5_cut.py        exits with an error if any check fails
"""
import argparse, os, sys
import numpy as np
from shapely.geometry import LineString
from shapely.ops import unary_union
from shapely.strtree import STRtree
import settings as S
import s4_wiggle
from s1_lens import DESIGN, INNER, LEDGE, OUTLINE, frame, mouth_strip, pyplot


def parts(g):
    return list(getattr(g, "geoms", [g]))


def biggest(g):
    return max((p for p in parts(g) if p.geom_type == "Polygon"), key=lambda p: p.area)


# ------------------------------------------------------------------ cutting
def gap_line(raw, lines, glass, i, step=0.05):
    """Gap line i on the lens, from the drivers to the rim, and 1 mm past both ends."""
    n, m = lines.count[glass], lines.count[1-glass]
    t = np.arange(0, m+step, step); a = lines.position(raw, glass, i, t)
    last = np.where((np.abs(a)/n)**S.ROUND+(t/m)**S.ROUND <= 1)[0][-1]
    P = lines.map.inverse(lines.onto_paper(glass, a, t)[:last+1])
    beyond = lambda end, inner: end+(end-inner)/np.linalg.norm(end-inner)
    return LineString(np.vstack([beyond(P[0], P[3]), P, beyond(P[-1], P[-4])]))


def cut(raw, lines):
    """Slice the lens along the gap lines.  Returns ((front, back) strokes, (front, back) lines)."""
    strokes, gaps = [], []
    for g in (0, 1):
        n = lines.count[g]; L = [gap_line(raw, lines, g, i) for i in range(1, n)]
        pieces = [[] for _ in range(n)]
        for p in parts(lines.warp.domain.difference(unary_union([q.buffer(S.GAP/2) for q in L]))):
            uv = lines.map([p.representative_point().coords[0]])[0][0]      # which stroke is it?
            at = lines.position(raw, g, np.arange(1, n), np.full(n-1, uv[1-g]))
            pieces[int((uv[g] > at).sum())].append(p)
        main = [max(p, key=lambda q: q.area) for p in pieces]
        crumbs = [c for p, q in zip(pieces, main) for c in p if c is not q and c.area > 0.02]
        strokes.append(adopt(main, crumbs, lines.warp.domain)); gaps.append(L)
    return strokes, gaps


def adopt(strokes, crumbs, domain):
    """Bits cut off at the rim join the neighbour they touch most, so they can darken too."""
    for c in crumbs:
        near = c.buffer(1.5*S.GAP)
        i = max(range(len(strokes)), key=lambda j: near.intersection(strokes[j]).area)
        others = unary_union([s for j, s in enumerate(strokes) if j != i]).buffer(S.GAP)
        strokes[i] = biggest(unary_union([strokes[i], near.intersection(domain).difference(others)]))
    return strokes


# ------------------------------------------------------------------ checking
def problems(strokes, gaps):
    """Everything that would make this lens not work, in words.  Empty list = good."""
    bad, mouth = [], mouth_strip()
    for name, glass in zip(("front", "back"), strokes):
        for i, s in enumerate(glass):
            if s.geom_type != "Polygon" or not s.is_valid:
                bad.append(f"{name} {i} is in pieces")
            if not s.intersects(mouth):
                bad.append(f"{name} {i} does not reach the drivers")
            bad += [f"{name} {i} and {j} are closer than the gap" for j in STRtree(glass).query(s.buffer(S.GAP))
                    if j > i and s.distance(glass[j]) < S.GAP-0.002]
        bad += [f"{name} {i} is thinner than {S.MIN_TRACE*1000:.0f} um" for i in too_thin(glass)]
    if most_crossings(gaps) > 1:
        bad.append("a front and a back gap line cross more than once")
    return bad


def most_crossings(gaps):
    tree, worst = STRtree(gaps[1]), 0
    for a in gaps[0]:
        a = a.intersection(INNER)
        for j in tree.query(a):
            worst = max(worst, sum(not p.is_empty for p in parts(a.intersection(gaps[1][j]))))
    return worst


def too_thin(glass, width=S.MIN_TRACE):
    """Strokes that a brush this wide could not paint from the drivers to (nearly) the end."""
    mouth, bad = mouth_strip().buffer(0.3), []
    for i, s in enumerate(glass):
        core = s.buffer(-(width/2-0.001))           # where the middle of the brush can go
        if core.is_empty or not biggest(core).intersects(mouth) or biggest(core).area < 0.95*core.area:
            bad.append(i)
    return bad


def narrowest_um(strokes):
    """Widest brush (um) that can still paint every stroke."""
    return max((w for w in np.arange(30, 125, 2.5) if not any(too_thin(g, w/1000) for g in strokes)), default=0)


def dark_area(strokes):
    """What goes dark with everything switched on: only where front and back strokes overlap."""
    return unary_union(strokes[0]).intersection(unary_union(strokes[1])).intersection(INNER)


# ------------------------------------------------------------------ files and pictures
def write_gds(strokes, path):
    import gdstk
    lib = gdstk.Library(unit=1e-3, precision=1e-9); cell = lib.new_cell("LENS")
    for layer, shapes in enumerate(([OUTLINE], *strokes, [LEDGE])):
        for i, s in enumerate(shapes):
            holes = [gdstk.Polygon(list(h.coords)) for h in s.interiors]
            cell.add(*gdstk.boolean(gdstk.Polygon(list(s.exterior.coords)), holes, "not",
                                    precision=1e-4, layer=layer, datatype=i))
    lib.write_gds(path)


def paint(ax, glass, title):
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path
    colours = pyplot().get_cmap("tab20")
    for i, s in enumerate(glass):
        rings = [Path(np.asarray(r.coords), closed=True) for r in (s.exterior, *s.interiors)]
        ax.add_patch(PathPatch(Path.make_compound_path(*rings), fc=colours((i*7) % 20), lw=0))
    frame(ax, title)


def draw(strokes, gaps, domain, path):
    plt = pyplot(); fig, ax = plt.subplots(2, 2, figsize=(15, 11.5), layout="constrained")
    paint(ax[0, 0], strokes[0], f"{len(strokes[0])} front strokes")
    paint(ax[0, 1], strokes[1], f"{len(strokes[1])} back strokes")
    for a in ax[1]:
        for L, colour in zip(gaps, ("C0", "C3")):
            for p in (p for q in L for p in parts(q.intersection(domain)) if p.geom_type == "LineString"):
                a.plot(*p.xy, colour, lw=0.7)
    frame(ax[1, 0], "all gaps: front blue, back red")
    frame(ax[1, 1], "the tightest place: where strokes come in"); ax[1, 1].set(xlim=(-2.2, 9), ylim=(28, 40.4))
    fig.savefig(path, dpi=80); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", default=DESIGN); a = ap.parse_args()
    lines, raw, _ = s4_wiggle.load(a.folder); strokes, gaps = cut(raw, lines)
    draw(strokes, gaps, lines.warp.domain, os.path.join(a.folder, "5_strokes.png"))
    write_gds(strokes, os.path.join(a.folder, "5_strokes.gds"))
    bad = problems(strokes, gaps)
    print(f"{len(strokes[0])} front and {len(strokes[1])} back strokes, narrowest {narrowest_um(strokes):.0f} um")
    print("\n".join(bad) or "no problems found"); sys.exit(bool(bad))
