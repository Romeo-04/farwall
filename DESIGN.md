# Design

**Brief.** The landing page persuades: someone who has never thought about lenses should see a wall
move and want to check a photo. The checker is operated: someone with a listing open needs an answer
on a phone, in daylight, in a few seconds.

**Signature: the far wall moves.** One marigold wall runs through everything. It rolls away when the
lens gets wider, it carries the headline, it is the drop area in the checker, and it fills the screen
at the end of the page.

## Where the look comes from

| Reference | Taken from it | Not taken |
|---|---|---|
| teenage.engineering, TP-7 page | One full picture and very few words on each screen. Fine line drawing on a pale ground | Tiny grey text |
| leica-camera.com, M lenses | Dark scalloped grip, engraved numbers, a second scale in one accent colour | Black and red |
| apple.com, AirPods Pro | The scroll drives the object. The main button is always near | Glass, gradients |
| Luis Barragán's houses | A single wall in one strong colour, with a patch of sun on it | The other colours |
| The dolly zoom in *Vertigo* | The room changes depth while the bed stays the same size | The menace |
| Cutaway film sets | The room as an open box with plywood backs, seen by the crew | |

The two impeccable steps that ask a person to roll and pick a concept were skipped: the request was to
finish without stopping, and `DESIGN-WORKFLOW.md` starts from references. No image generator was used.
Everything in the pictures was modelled and lit for this project (`scene/`).

## Tokens

`web/src/styles/tokens.css` owns the values. Components use tokens only, and the 3D reads the same
variables from the page, so a colour is written once.

- **Colour.** A pale lilac page, a deep plum ink tinted from the same hue, and one accent: marigold.
  Marigold means "this moves or this answers": the wall, the main button, the index line on the lens
  and on the caliper. It is too light for thin marks or text on the page, so there it always sits next
  to ink.
- **Type.** One family, Science Gothic, because its width can change. Width carries meaning: the last
  line of the headline is drawn wider than the rest, as the photo is. Six sizes. Three weights.
- **Space.** Steps of 4 px. More space above a heading than below it.
- **Shape.** Prints have square corners, as paper has. Things you press have 6 px corners.
- **Depth.** Things that lie on something cast a shadow, soft and downward: the prints, the tools, and
  the sheet of results that slides over the lens. Panels do not.

## Motion

- The scroll moves the camera and the lens. Nothing plays on its own except one opening move: the lens
  turns from 0.5x to 1x and the wall comes in.
- Position and lens follow the finger with a short lag of about 90 ms. Everything else is a direct
  function of the scroll, so scrolling back undoes it.
- Before the model reads, the photo turns over like a paper card, and on its back is a photo of a real kitchen. The model
  was made for real photos, so the page does not show it a drawn one. A print that only got narrower would look like the
  squeeze that comes next.
- In the results nothing moves by itself. Pick a photo in the chart and the lens beside it turns to that
  photo's reading.
- With reduced motion there is no lag and no opening move. Each chapter shows its key moments as still
  views.

## Layout

- Wide screens: words on the left, the set on the right, the lens at the lower edge.
- Phones: a portrait crop of the room fills the top, the words are short, and the photo and the lens
  sit side by side under the set.
- Empty boxes in the page decide where each 3D object goes. CSS moves the boxes, the scene follows.

## Not allowed

Small labels above headings, section numbers, rows of equal cards, big-number tiles, gradient text,
blur as decoration, emoji as icons, and any word that accuses the photographer.
