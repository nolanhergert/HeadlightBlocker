"""How many strokes per glass?  Tries combinations and prints a score; lowest is best.

score = stage 3's numbers with a random wiggle + PIXEL x stroke width at the eye (mm)
                                               + CORNER x crowded corner (mm2)
The scores are close and the wiggles are not optimized, so treat this as a shortlist.

Run:  python choose_counts.py        (about 8 minutes)
"""
import itertools
import settings as S
from s2_warp import make_warp
from s3_optics import FAST, yardstick
from s4_wiggle import Lines, score_near_eye
from s6_report import max_sheet_ohm

OPTIONS, PIXEL, CORNER = (32, 36, 40), 2.0, 0.02

if __name__ == "__main__":
    ref, table = yardstick(FAST), []
    for count in itertools.product(OPTIONS, OPTIONS):
        lines = Lines(make_warp(count, 300)); raw = lines.random()
        w, m = lines.warp.summary(), score_near_eye(raw, lines, FAST)
        see = m["ghost"]/ref["ghost"]+m["far"]/ref["far"]+m["ripple"]/0.10+0.5*m["area"]/ref["area"]
        score = see+PIXEL*w["eye"].mean()+CORNER*w["crowded_mm2"]; table.append((score, count))
        print(f"{count[0]} front, {count[1]} back: score {score:.2f} = optics {see:.2f}, eye {w['eye'].mean():.2f} mm, "
              f"corner {w['crowded_mm2']:.0f} mm2; ITO up to {max_sheet_ohm(raw, lines):.0f} ohm/sq", flush=True)
    print("lowest:", min(table)[1])
