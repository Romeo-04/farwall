# Product

What Farwall is for and who uses it. Written from the brief in `docs/goal-and-approach.md`. Lines
marked *assumed* are guesses that no user has confirmed.

## In one sentence

Farwall reads a room photo and says how wide the lens was and whether the photo was stretched, on the
visitor's own device.

## People

- **Someone choosing a room from photos.** Has a listing open, usually on a phone, and two or three
  photos to compare. Wants a plain answer in seconds. *Assumed.*
- **Someone listing a room.** Wants to know what their own photo does to the room before they publish
  it. *Assumed.*
- **Someone reviewing the project.** Reads the page like an engineer: what is new, how it was tested,
  where it fails.

## The two surfaces

| Surface | Mode | Its one job |
|---|---|---|
| Landing page `/` | Persuade | Make the visitor see a lens push a wall away, then check a photo |
| Photo checker `/check/` | Operate | Turn one photo into a reading the visitor understands |

## Voice

- Short, plain sentences. The words in `AGENTS.md`, one word for one thing.
- Describe the lens, never the person who took the photo. A wide lens is often the only way to show a
  small room at all.
- Say what is not known. A range goes with every number.
- No metres for the visitor's own room. One photo cannot give them.

## Anti-goals

- A verdict such as "fake" or "misleading".
- A photo that leaves the device.
- 3D that decorates. Every moving part shows how a lens or a stretch works.
