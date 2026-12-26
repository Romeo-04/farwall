# Farwall: design

*Is this room smaller than it looks?*

Started 2026-12-25. Build size: **System** (a new project), so every step of the build workflow
applies.

## The problem

A very wide lens makes a small room look deep. A phone's 0.5x camera (13 mm) shows about 106° across
where the main camera (26 mm) shows about 67°. The bed stays the same and the far wall moves away.
Stretching the photo sideways makes the room look wider still.

Someone choosing a hotel or a flat from photos sees neither trick. Camera files record the lens, but
that note is often missing by the time a photo reaches a web page, so the only evidence left is the
picture.

## The goal

Give anyone who looks at a room photo a plain answer to two questions, on their own device:

1. How wide was the lens, and how much deeper does it make the room look?
2. Was the photo stretched sideways?

Each answer comes with a range, and with "not sure" when the photo does not show enough.

Second goal: a portfolio project whose claims can be checked. The model is measured on real photos it
has never seen, next to the best free tools, and the page shows the losses as well as the wins.

## Who it is for

- Someone comparing hotel rooms or rentals from photos.
- Someone who lists a room and wants to show it honestly.
- A reviewer reading this as an engineering project.

## Not in scope

- The room's size in metres. One photo cannot give it without a known object.
- Calling a photo a lie. The page says what the lens did, not what someone meant.
- Reading listings from booking sites, accounts, a server or stored photos.
- Edits other than sideways stretch, such as removed objects or generated rooms.

## What was already known

Checked before the design. Short searches, not a full literature review.

| Question | Answer |
|---|---|
| Can software read the lens from one photo? | Yes. GeoCalib (2024) and LiteCalib (2026) do it well and are free. |
| Do they notice a sideways stretch in a room photo? | LiteCalib did not. In a first try with 44 rooms made 20% wider it was no better than a coin flip. `docs/evaluation.md` has the full test. |
| Is there a consumer tool that checks lens tricks in listing photos? | None found. |
| Is there a public test made of real room photos with known lenses? | None found. |
| Is there a version small enough for a web page? | None found. LiteCalib small is 107 MB. |

## Three ways to build it

| | A. Wrap the free tool | **B. One tiny model, two answers** | C. A public test only |
|---|---|---|---|
| What it is | Put LiteCalib behind a page | Train a small model for lens and stretch, run it in the browser | Publish a test of real room photos and score every tool |
| Lens | Best available | Likely a little worse than A | Not a product |
| Stretch | Misses it | The part nobody covers | Would only show the gap |
| Size to load | 107 MB | Under 10 MB | None |
| Risk | Low, and little of it is ours | Training may fall short | Low, and useful to few people |

**Chosen: B**, with the test from C built as its measuring stick and the tool from A as the rival to
report against. A is little more than a wrapper. C alone helps nobody pick a room.

What would reverse this: if the small model cannot spot a 20% stretch clearly better than chance, the
only new part is gone. Then A with an honest page is the better product.

## The idea the model rests on

Squeeze every photo to one fixed shape before the model sees it. The model then answers one question:
*what did this look like when it was taken?* It returns two angles, across and up-down.

- The angles give the **lens**.
- Their ratio gives the **true shape** of the photo. If the file has another shape, somebody
  stretched it.

The model never sees the file's own shape, so stretching the file cannot change its answer. This holds
by construction and needs no training. `docs/methods.md` has the derivation, and explains why tools
that rely on straight lines alone must miss a stretch in a level photo.

## Checks that can fail

The targets were set before training, all but M1b. `docs/evaluation.md` records what happened.

| # | Check | Target |
|---|---|---|
| M1 | Typical lens miss on real room photos by photographers the model never saw | 10% or less |
| M1b | The typical miss for very wide, wide, normal and long lenses, averaged | 12% or less |
| M2 | Very wide photos (20 mm or less) ranked above the rest | 0.95 or more (1.00 is perfect) |
| M3 | Photos stretched by 20% ranked above untouched ones, with file shapes matched so that shape gives nothing away | 0.85 or more |
| M4 | The range the model gives holds the truth as often as it claims (stated 80%) | 72% to 88% |
| M5 | Model file size | 10 MB or less |
| M6 | Same pixels, same answer in Python and in the browser | Within 1% |
| P1 | Checking a photo sends nothing over the network | No request |
| P2 | Broken, tiny, huge or non-image files, and photos that are not rooms | A clear message for each |
| P3 | Keyboard, touch and reduced motion all complete the main task | All three |
| P4 | The page is readable before the 3D loads and when 3D is unavailable | Both |

M1b was added on 2026-12-26, before the final test was run. Half of the test photos turned out to come from
a phone's main camera, so a tool that says "26 mm" to everything has a typical miss of 8% and passes M1.
Counted by kind of lens it misses by a third.

## Risks

| Risk | What reduces it |
|---|---|
| The model is weaker than the free tool on the lens | Say so on the page. The new parts are stretch, size and privacy. |
| Test photos leak into training | Split by photographer, not by photo. |
| The model learns a shortcut, such as blur | Randomise blur, noise and compression apart from the label. Test on real photos. |
| Real listing photos differ from the test photos | Not tested. State it wherever the numbers appear. |
| A reader takes "very wide lens" as an accusation | Neutral wording, and a line on why wide lenses are often a fair choice. |
| The 3D page is heavy | Text first, 3D after, a still picture when 3D is unavailable. |
