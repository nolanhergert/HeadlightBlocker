# Project brief

Can selective dimming make glare more comfortable while preserving nearby detail?
A prescription clip-on is a useful first prototype. The broader goal is an open
design that thousands of people choose regularly and someone can sustainably
manufacture and support. Form factor, price and business model remain open.

## What could change the design?

- **Vision.** [Early interviews](glare-research.md) suggest discomfort and loss
  of visibility are separate problems. Compare both in stationary, controlled
  tests with and without glare. No driving safety claims.
- **Control.** A vendor conversation suggests some wearers prefer manual tint.
  Test automatic tracking with and without adjustable strength. Observe overrides
  and which mode people choose on a second session. See the [CES guide](ces.md).
- **Sensing.** Early PAC9001LT tests suggest small lights can fall in insensitive
  regions. Sweep a point source across a pixel and compare worst-case detection
  and localization with and without slight defocus.
- **Power.** Treat 50 µA average as an estimate. Check operating states against
  PPK II traces. Compare size, cost, charging and development effort before
  committing to solar or custom silicon.
- **Demand.** Use realistic mock-ups and recent behavior to test willingness to
  wear and pay. Track support time and exceptions alongside unit economics.

## First engineering experiment

Can grouping identical LCD rows improve selection ratio without ghosting?
Compare conventional and grouped drive on the same masks, including crossing
spots. Compute each pixel's RMS and mean voltage from the row minus column
waveforms over time. Check simple examples by hand, then compare optical
predictions with measured transmission. Voltage alone cannot establish contrast.

Rust for shared algorithms and Python for independent checks and optimization
are candidates. Prove the split on one example before adding more infrastructure.
The [wiki](https://github.com/nolanhergert/HeadlightBlocker/wiki) is a lab notebook.
Treat its provisional conclusions as leads.
