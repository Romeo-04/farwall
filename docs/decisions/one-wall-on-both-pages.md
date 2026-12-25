# One wall joins the two pages

Decided 2026-12-26. In use.

**The question.** The landing page and the checker are two pages with two jobs. How does one lead to the other
without a white flash and a new world?

**The choice.** The far wall of the room on the landing page is the drop area of the checker. A click sends the camera
up to the wall in about half a second and stops where the checker shows the same wall. Then the browser blends one
page into the other. The Back button plays it the other way.

**Why.** Two plain pages load fast, have their own addresses and work without the 3D. The wall is the one thing that
both have, and the visitor has been looking at it all the time.

**Not chosen.** One large page with both in it. The checker would wait for a 3D room that it does not need.

**Easy to undo by accident.** The rule that lets the browser blend pages (`@view-transition`) must stand in the page
itself. In the style sheet it usually comes too late, and the blend happened in 0 or 1 of 5 tries. In the page it
worked in 6 of 6. The security rule allows this one piece of style by its fingerprint.

**What it costs.** Browsers that cannot blend pages show a plain cut at the end of the flight. With reduced motion, or
without 3D, it is an ordinary link.

**What would undo it.** A redesign in which the checker has no wall.
