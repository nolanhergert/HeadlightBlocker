There's been a lot of interesting ideas coming out of the LLMs...

## Really small/efficient
### Camera chip
Make a custom camera chip using wafer space. 
  * Can put gold bumps on it and mount it on the back of the pcb, facing forwards (with a hole in the PCB). This way you don't have to do solder balls on the backside like a normal camera chip, which is more expensive (not sure how much)
  * Pinhole lens can be made by cutting a ~50um hole with specialized laser (not xtool in shop, but potentially some places in hillsboro) potentially in the back of a small solar panel. Need to not have a cylindrical hole, but rather a cone shaped one so you don't limit your FOV.
  * Other optimizations are possible (like Chris Mullin's original chip) don't quite understand them yet.
  
Likely go with a pinhole lens for simplicity, although having multiple pinhole apertures and other stuff is possible too. I likely won't suffer from lack of light.


## Lens
Super important, regardless of camera chip used. Guest host is ideal, and apparently a 4-6x contrast difference is possible (80% VLT to 20% VLT or a little lower, both of which are required to be useful and legal for nighttime driving)
