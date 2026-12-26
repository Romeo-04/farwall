# The page says less when the model is unsure

Decided 2026-12-26. In use.

**The question.** What does a visitor read when the model may be wrong?

**The choice.**

- Every number has a range that held the truth for 80% of the validation photos.
- "Wider than it was" appears only when the measured stretch is large for how sure the model is of *this* photo. The
  limit lets 5 in 100 untouched validation photos through, on each side.
- Otherwise the page says "no clear sign of stretching". It never says "not stretched".
- A picture that does not look like a room, or is longer than 2.4 to 1, gets no verdict at all, and the headline
  says why.

**Why.** A wrong warning can cost somebody a guest. A missed one leaves the visitor where they were before. The two
are not equal, so the limit is strict, and the page says openly that many stretches pass without a warning.

**Not chosen.** A score such as "87% sure it was stretched". People read such a number as a fact about the photo. It
would be a fact about the training data.

**What it costs.** Fewer than half of the photos stretched by 20% get a warning. The page shows how many.

**What the final test said** (added 2026-12-26). About twice as many untouched photos got a warning as planned, because the
validation photos were easier than the test photos. The limits stay as they are: moving them after seeing the test would
be tuning on it. The page tells visitors how often a warning was wrong in the test, not how often it was planned to be.

**What would undo it.** A model that is much better at stretches. Then the limits can be fitted again: they are two
numbers in `contract/model.json`.
