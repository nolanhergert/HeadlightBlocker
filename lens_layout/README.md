# Lens layout

**Question:** how should the electrodes of one lens be shaped, so the whole lens can darken
and the pattern stays as invisible and intuitive as possible?

**Approach:** each electrode is one brush stroke that starts at the driver chips by the nose
and sweeps across the lens. Front and back glass each have their own strokes; a pixel is where
one crosses the other. There are no rows, columns or separate traces.

**Status:** calculated, not measured. Inputs we have not measured are marked `GUESS` in
[`settings.py`](settings.py).

## The stages

Every stage is one file. It says what it does at the top, runs on its own, and leaves a
picture in `design/`. Read them in order; each only uses the ones before it.

| Stage | Question it answers | Look at |
|---|---|---|
| `s1_lens.py` | What shape do we fill, and where should pixels be fine? | `1_lens.png` |
| `s2_warp.py` | Which big sweeping curves do the strokes follow? | `2_warp.png` |
| `s3_optics.py` | How visible is a given pattern of gaps? | `3_optics.png` |
| `s4_wiggle.py` | Which small wiggles make it least visible? | `4_wiggle.png` |
| `s5_cut.py` | What are the exact shapes, and is anything broken? | `5_strokes.png` |
| `s6_report.py` | Can it be driven, and how good is it? | `6_report.png` |

The design itself is two small files: `design/2_warp.npz` and `design/4_wiggle.npz`.
Everything else is made from them.

## Try it

    pip install -r requirements.txt
    pytest -q                                   # about a minute
    python s4_wiggle.py --draw                  # redraw one stage of the saved design

Experiment in a copy, so the saved design stays put:

    python s2_warp.py --folder try --count 40 40
    python s4_wiggle.py --folder try --steps 2000
    python s5_cut.py --folder try
    python s6_report.py --folder try

## Automatic checks

GitHub runs the tests on every pull request that touches this folder. To design a lens from
scratch there, open Actions, Lens layout, **Run workflow**. It shows the new report beside the
saved one, keeps the pictures and mask file for 30 days, and fails only if the lens has
fabrication problems. Whether the optics got better is for a person to judge.

## Words used in the code

- **gap line**: the 50 um strip without ITO between two strokes
- **mouth**: the stretch of ledge where one glass's strokes come in
- **graph paper, U and V**: the lens flattened so that front gap line 7 is simply `U = 7`
- **reach**: how far a gap line may wiggle at one spot
- **crowded**: more than a quarter of the area is gap, so it cannot get properly dark
