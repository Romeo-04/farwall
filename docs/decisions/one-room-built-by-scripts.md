# One room, built by scripts, lit in advance

Decided 2026-12-25. In use.

**The question.** The landing page must show a room whose far wall moves while the photo of it stays the same. Where does
that room come from?

**The choice.** One hotel room and its film set, built by Python scripts in Blender (`scene/`). The light is worked
out once and painted into the pictures. The browser draws painted shapes and lights nothing.

**Why.** The story needs exact sizes: twice as deep, and still the same photo, dot for dot. A script can promise that,
a bought model cannot. Painted light looks soft on a phone and costs it nothing.

**Not chosen.**

- Free models from the internet: mixed styles, mixed licences, no control over depth.
- Light worked out in the browser: too slow on phones, or too hard-edged.
- Pictures from an image generator: they cannot be walked around, and the walls would not follow one lens.

**Where there is no 3D** the page shows stills of the same room. `npm run stills` draws them from the same poses,
together with the photo that the model reads on the page and the picture for shared links. Run it after any change to
the room, the tools or the poses, and `ml/scripts/read_pictures.py` after that.

**Added 2026-12-26: one photo on the landing page is not of this room.** Where the model reads, the page shows a real
kitchen, and says so. At first it showed this room there. The model was made for real photos, and it misread the drawn
one. The kitchen was picked after its reading was known. It shows how the model works, not how well.

**What it costs.** A change to the furniture means seven minutes of baking.

**What would undo it.** A page that has to show the visitor's own room. That needs shapes made on the spot.
