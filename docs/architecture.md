
# Prototype

## Camera
HM0360 has existing flat flex breakouts for $10. Good enough

## Glasses Lens
Super important, regardless of camera chip used. Guest host is ideal, and apparently a 4-6x contrast difference is possible (80% VLT to 20% VLT or a little lower, both of which are required to be useful and legal for nighttime driving). Vendor only has 50um spacing on their GHLCD process right now, but there's no technical reason against a smaller spacing. Just requires time on a more expensive machine.

Currently evaluating ST8016S which has gold bumps already and 160 pins, which I can subdivide into 40 pins (good enough!)

# V1
## Camera chip
PAC9001LT is smaller and lower power, but will take a bit of NRE to mount and deal with low fill factor and low resolution (pinhole lens?)



# V2
### Custom camera chip
Make a custom camera chip using wafer space. 
  * Can put gold bumps on it and mount it on the back of the pcb, facing forwards (with a hole in the PCB). This way you don't have to do solder balls on the backside like a normal camera chip, which is more expensive (not sure how much)
    * Min feasible JLCPCB spacing is .4mm in extreme limit (via in pad), up to .65mm (fairly standard stuff). I would need this many pins: LCDs: 5 or 6? Solar panel: 1, battery: 1, external power, 1, debugging, 1. So, 10 balls? Gemini thinks that that is still compatible with a 1x1mm camera in the center and having balls around the edges of a *quarter-slot* chip, crazy!
    * Probably will need underfill for production, which increases complexity and cost. But it's solvable.
    * Another word for this is a WLCSP -- Wafer-level chip-scale package, all over at least an iPhone, I'm sure other phones and products too.
  * Pinhole lens can be made by cutting a ~50um hole with specialized laser (not xtool in shop, but potentially some places in hillsboro) potentially in the back of a small solar panel. Need to not have a cylindrical hole, but rather a cone shaped one so you don't limit your FOV.
  * Other optimizations are possible (like Chris Mullin's original chip) don't quite understand them yet.
  * Existing GitHub projects (not completed yet): https://github.com/njcoburn/OPENIMAGESENSOR and https://github.com/baal86/ttgf-analog-openschnapp to some extent too
  
Likely go with a pinhole lens for simplicity, although having multiple pinhole apertures and other stuff is possible too. I likely won't suffer from lack of light.


