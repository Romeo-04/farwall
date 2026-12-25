# Every photo is squeezed into one frame

Decided 2026-12-25. In use.

**The question.** How does a model tell that a photo was stretched, when files come in every shape?

**The choice.** Every photo is squeezed into one frame of 288 x 224 before the model sees it. The model says what
shape the photo had when it was taken. Only then is that compared with the shape of the file.

**Why.** A photo and its stretched copy become the same picture in the frame, so the model must give both the
same answer. That holds without any training, and it can be tested with one line of arithmetic. The model
never learns which file shapes are often stretched, because it never sees them.

**Not chosen.** Showing the model stretched files and asking "stretched or not?". It would learn hints such as "square
files are fine", and it would have to be trained for every amount of stretch.

**What it costs.** Furniture looks unnatural in the frame, which makes it harder to judge. The second look brings
that back (`methods.md`, "Look twice").

**What would undo it.** Nothing small. The frame is built into the training data, the exported model, the browser and
the shared examples. A frame of another size means training again.
