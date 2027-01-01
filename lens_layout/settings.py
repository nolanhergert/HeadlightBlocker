"""Every number you might want to change, in one place.  Units: mm unless noted.

Where each number comes from:
  CHOICE  a design decision          VENDOR  from a datasheet or supplier
  GUESS   not measured yet, so results that depend on it are calculations, not facts
"""
import numpy as np

# ---- glass and electrodes
GAP = 0.050                     # VENDOR  bare strip between two electrodes
MIN_TRACE = 0.050               # GUESS   narrowest electrode the LCD fab is happy with
EDGE = 0.3                      # GUESS   edge seal around the lens
LIMIT = 40                      # VENDOR  outputs per ST7065C, so at most 40 strokes per glass
CHIP = (2.31, 1.83)             # VENDOR  ST7065C bare die (datasheet V1.4a)

# ---- stage 1: where strokes start, and where wearers look
EYE = np.array((25.0, 27.0))    # GUESS   straight-ahead point of an average wearer
EYE_REACH = (5.0, 2.0)          # CHOICE  eyes sit up to this far from EYE (across, up/down);
                                #         5 mm per eye = pupil distance 10 mm either side of average
FOCUS = 2.2                     # CHOICE  strokes per mm at the eye = (1+FOCUS) x at the edge
FOCUS_SIZE = 6.0                # CHOICE  distance over which the fine area fades out
MOUTH = 4.9                     # CHOICE  length of ledge edge where one glass's strokes come in
MOUTH_TOP = 39.0                # CHOICE  y of the first front stroke
STUB = 0.4                      # CHOICE  strokes run this far onto the ledge

# ---- stage 2: the warp
ROUND = 3.0                     # CHOICE  the rim becomes the curve u^ROUND + v^ROUND = 1
CROWDED = 0.25                  # CHOICE  a spot is "crowded" when more than this share is gap
TIGHTEST = 0.135                # CHOICE  wanted room for one stroke plus its gap
SQUARE_ON = 1.0                 # weight: front and back strokes should cross at right angles
CROWDING = 80.0                 # weight: keep the crowded corner small
SQUEEZED = 3e4                  # weight: no stroke tighter than TIGHTEST
FINER = 0.4                     # weight: more, smaller pixels overall
MESH, FINE_MESH = 0.45, 0.25    # net spacing while searching, and for the final answer
STIFF_GRID = 4.0                # spacing of the stiffness controls

# ---- stage 3: optics
PUPIL = 5.0                     # GUESS   pupil diameter at night
WAVE = 0.55e-3                  # green light
ITO_PHASE = 0.4                 # GUESS   phase step of one ITO layer, radians
DARK_T = 0.1                    # GUESS   light amplitude through a dark pixel (0.1 = 1% of light)
EYE_BLUR = 0.15                 # GUESS   the eye's own blur, mrad

# ---- stage 4: the wiggle
MIN_STRIP = 0.16                # CHOICE  wiggles leave each stroke at least this wide
STEEPEST = 1.2                  # CHOICE  steepest wiggle on the real lens (1.2 = 50 degrees)
MOST = 0.45                     # a line moves at most this share of a stroke; must stay below 0.5
STYLE_SEED, STYLE = 3, 0.7      # random starting wiggle: which one, how strong
GAZE_SIGMA = 7.0                # GUESS   how far the line of sight wanders from the eye region
WEIGHTS = dict(ghost=1.0, far=1.0, ripple=1.0, area=0.5, bend=0.1)

# ---- stage 6: driving it
FPS, SCANS_PER_FRAME = 30, 2    # CHOICE
RECTS = 6                       # CHOICE  independent dark rectangles
SETTLE = 0.05                   # CHOICE  a pixel must get within 5% of its voltage
R_DRIVER = 5e3                  # GUESS   ohm
EPS_R, CELL_GAP = 10.0, 8e-6    # GUESS   liquid crystal permittivity; cell gap in metres
