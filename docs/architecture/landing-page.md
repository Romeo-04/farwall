# The story on the landing page

The landing page shows with one real 3D room how a lens and a stretch change a photo. Scrolling moves the
visitor through seven chapters, and every picture of that room is drawn live.

Status: matches the code at commit bc77d15

## Parts

**What turns a scroll position into a picture?**

```mermaid
flowchart LR
  html["index.html<br/>words and empty boxes"] -->|"measure()"| main["landing/main.ts"]
  scroll["scroll, lens ring,<br/>picked dot"] --> main
  main -->|"poseAt(time, lens, layout)"| story["scene/story.ts<br/>numbers only"]
  story -->|"Pose"| stage["scene/stage.ts"]
  stage --> studio["studio.ts, set.ts<br/>the room, the photo of it"]
  stage --> card["card.ts<br/>the photo as a card"]
  stage --> tools["tools.ts<br/>lens barrel, caliper"]
  story -->|"Pose"| marks["marks.ts, words, labels"]
```

Notice: `story.ts` is the only file that knows the plot, and it cannot draw. It turns two numbers and the page's
layout into one `Pose`. So the whole film can be tested without a screen, and any moment can be reached from any
other, forwards or backwards.

## Main path

**What happens when the visitor scrolls?**

```mermaid
sequenceDiagram
  actor V as Visitor
  participant M as landing/main.ts
  participant S as scene/story.ts
  participant T as scene/stage.ts
  participant F as scene/studio.ts
  V->>M: scroll
  M->>S: timeAt(scrollY, tops, ends)
  S-->>M: asked.time
  M->>M: wake(), then frame() until shown is at asked
  M->>S: poseAt(time, lens, layout)
  S-->>M: Pose
  M->>T: draw(pose)
  T->>F: arrange(pose): build the room this deep, photograph it for the phone's screen
  T->>F: draw(pose): the set, seen by the crew
  T->>F: drawPhoto(pose): the photo, in its place on the page
  M->>V: words, labels and marks in their new places
```

Notice: the photo of this room is never a picture file. The room is photographed again in every frame by a second
camera that stands where the phone stands. That is why the photo can prove the point: change the lens, and it
changes the way a photo does.

**One photo is real.** The model was made for real rooms, so the page gives it one. On the way into the chapter
`read` the print turns over (`turnedOver` in `story.ts`, `Card.turn` in `card.ts`). On its back is a kitchen that was
made a fifth wider, `examples/kitchen.webp`, one of the checker's three examples. While the print turns, `develop`
photographs the room onto a picture of its own for the front of the card.

## When it fails

**What does the visitor get when 3D does not start, or breaks on the way?**

```mermaid
sequenceDiagram
  participant H as index.html
  participant M as landing/main.ts
  participant L as landing/live.ts
  H->>H: WebGL2, normal text, room enough? then class "live" before the first paint
  H->>H: main.ts is missing or breaks? class "live" removed
  M->>L: openStage(): three.js, room.glb, five pictures
  L-->>M: an error, or later: webglcontextlost
  M->>M: giveUp(reason)
  M->>H: classes "live" and "drawn" removed
  Note over H: The page is an article with pictures.<br/>Same words, same order, same links.
```

Notice: the article is the page as it is written in `index.html`. 3D is laid over it. Whatever goes wrong, the way
back is to take two class names away.

- **A slow connection.** The first screen is finished before any script is there. The style sheet alone works out where
  the far wall is in the still picture and puts the headline on it (`.sign:not([style])`). Later only the lens is added.
- **Large text, a tiny window.** Words that stand in a 3D place cannot grow. From 20 px text on, or in a window smaller
  than `data-stage` on `<html>` allows, the page is the article from the start. When the visitor zooms in while it is
  open, `giveUp` turns it into the article at the same chapter.
- **A turned phone.** The chapters are as high as the window, so they all get another height. `reshape` keeps the moment of
  the story and scrolls to where it is now (`scrollAt`).
- **A stopped click.** "Check a photo" first flies to the wall, then the browser loads the checker. When the visitor
  stops that, or comes back to a page the browser has kept, `comeBack` plays the flight the other way.
- **Reduced motion.** The 3D stays, but nothing travels: each chapter has two still views and the page cuts between
  them (`storyTime`).

## Types

**What does one moment of the story consist of?**

```mermaid
classDiagram
  class Layout {
    width, height
    chapters: Boxes[]
    reading: Reading
    dial: Reading
  }
  class Pose {
    lens, ring, shape, depth
    print, set, barrel: Box
    shot: Shot
    studio, opened, caliper
    turned, looks, told
  }
  class Shot {
    from, to: Point
    focal
  }
  class Box {
    x, y, width, height
  }
  Layout ..> Pose : poseAt
  Pose *-- Shot : the crew's camera
  Pose *-- Box : places on the screen
```

Notice: `lens` and `depth` are separate numbers. The chapter "One photo. Two rooms." doubles both, and the photo
stands still while the set behind it grows.

## Lifecycle

**Which states does the page go through?**

```mermaid
stateDiagram-v2
  [*] --> article: no WebGL2, large text, tiny window
  [*] --> live: WebGL2 is there
  live --> drawn: openStage is done
  live --> article: no script, or giveUp
  drawn --> article: giveUp
  drawn --> flying: a click on "Check a photo"
  flying --> [*]: the checker opens
  flying --> drawn: stopped, or Back
```

Notice: `live` means the layout is ready for 3D, `drawn` means the first picture is there. Between the two the
still picture `web/public/stills/wall.webp` holds the place, so nothing jumps.

## Trace of one real request

A window of 1440 x 900 pixels. The visitor scrolls into the chapter `rooms` and stops at 3,525 pixels.

| # | Where | Receives | Does | Returns |
|---|---|---|---|---|
| 1 | `landing/main.ts:146` `readScroll` | 3,525 | `timeAt`: `rooms` starts to stand still at 3,015 and stops at 4,230 | `asked.time` = **4.42**, the third chapter, 42% through |
| 2 | `landing/main.ts:180` `frame` | the time stamp | lets `shown` follow `asked`, about two thirds of the way every 90 ms | a time that ends at 4.42 |
| 3 | `scene/story.ts:197` `poseAt` | 4.42, lens 26, the layout | asks `poseOf('rooms', 0.42, …)` | depth **1.41**, lens **18.4 mm**, photo 342 x 256 at (64, 423) |
| 4 | `scene/set.ts:108` `arrange` | the pose | makes eleven parts 1.41 times as long, moves the far wall back by 1.41 m, takes lid and right wall away | the set is built |
| 5 | `scene/studio.ts:63` `shoot` | lens 18.4 mm | closes the room again, photographs it from the phone's eye onto the phone's own small screen | a picture of 320 x 240 |
| 6 | `scene/studio.ts:27` `draw` | the crew's camera at (6.5, 6.1, 6.2) | draws the open set over the whole page | the film set |
| 7 | `scene/studio.ts:33` `drawPhoto` | the box from step 3 | photographs the room a second time, straight onto the page | the photo |
| 8 | `scene/tools.ts:35` `draw` | ring 18.4 | turns the barrel to 18.4 mm, draws shadows, then metal | the lens |
| 9 | `landing/main.ts:211` `show` | the pose | moves the words, writes the labels where the lines are | "4.8 m" along the room, "2.8 m" along the bed |

In step 7 the far wall is 109.6 pixels wide. At the start of the chapter, with a room of 3.4 m and a lens of
13 mm, it was 109.6 pixels wide too. Nothing in the photo has moved.

Underneath:

- Nothing is awaited in a frame. `openStage` is the only asynchronous step, and it runs once.
- The light is baked into the pictures (`scene/README.md`). Drawing the room is only looking up colours, which is
  why the same room can be drawn three times per frame.
- `wake` starts the frames and `frame` ends them. A page at rest draws nothing.
- `frame` also tells `Pace` (`landing/pace.ts`) how long the last frame took. Where a typical frame takes more
  than 25 ms, fewer pixels are drawn, step by step. When that does not make the frames shorter, something else sets
  the pace, and the sharper picture comes back.
- `measure` reads the layout from the empty boxes in the HTML (`data-box`). The style sheet decides where
  the 3D goes, on a phone and on a desktop.

Cost: at most 210,000 triangles in 50 draws per frame, in `set` and `rooms`. That is the set twice and once
more from outside. The other chapters need less than 40% of that. The first visit loads three.js (0.6 MB, or 0.15 MB
when the host compresses it), the room (0.5 MB), its small pictures (0.2 MB) and the kitchen (0.1 MB). Large screens
then get sharper pictures of the room (0.6 MB).

## Why this shape

- **Chosen:** one pure function from time to pose. Scrolling back is then the same as scrolling forward, and a test
  can ask for any moment.
- **Rejected:** an animation library with a timeline per element. Each timeline has a state of its own, and a fast
  scroll or a change of the window's size leaves them out of step.
- **Rejected:** a film made in advance. It would be larger than the room, blurry on large screens, and the visitor
  could not turn the lens.
- **Rejected:** a second canvas for the photo. Two canvases never land on the screen in the same frame for sure, and
  the headline has to stay on the wall.
- **Rejected:** a print that just gets narrower when the kitchen comes. It would look like the squeeze, which is the
  very next thing that happens.
- This would change if a chapter had to react to more than scroll, lens and picked dot.

## Easy to get wrong

- Lenses and depths blend by ratio (`mixRatio`), positions by difference (`mix`). Mixed up, the far wall
  jumps in the middle of a move.
- The boxes in `Layout` are places on the screen, not in the page. The lens beside the results is the one
  exception: it scrolls with the page, so `poseNow` moves it.
- `shoot` changes the set for the phone's eye and hands back a function that undoes it. Draw nothing between the
  two.
- `toTheWall` must end exactly where the checker's `.wall` shows the same wall. When one of them changes,
  the page change shows a jump. A test in `story.test.ts` holds the numbers, `check:page` goes there and back.
- The headline's place is worked out twice: by `wallOf` and `fitSign`, and by the style sheet for the time before them.
  `check:page` lets them differ by less than two pixels at three window sizes.
- The picture on the back of the card is an illustration, not evidence. It was picked after its reading was known. Whatever
  the page claims about the model has to come from the final test.
- The numbers beside the photo in `read` come from `contract/readings.json`. Run
  `ml/scripts/read_pictures.py` after every export. Until then the build stops, because it would tell what an older
  model said.
