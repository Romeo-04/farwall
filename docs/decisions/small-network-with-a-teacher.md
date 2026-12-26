# A small network, taught by a large one

Decided 2026-12-26. In use. What came of it is at the end.

**The question.** How large may the network be, when every visitor has to load it and run it?

**The choice.** A very small one: MobileNetV4 small, 2.5 million numbers, a file of 5 MB. While it practises, a
network ten times as large (DINOv2 small, `ml/farwall/teacher.py`) looks at the same pictures and tells it which
shape it sees. The large one never leaves the computer where the training runs.

**Why.**

- Reading the lens was good enough early. Finding a stretch was not. More photos would hardly have helped: the
  small network was almost as good on photos it had never seen as on those it had practised with. What it
  lacked was a good teacher, not material.
- The one true answer is a rough lesson. Two photos that look alike can have different true shapes, so part of
  every answer is chance. The large network says what the picture itself shows and leaves the chance out.

**Not chosen.**

- The large network in the browser. About 50 MB, where 10 MB is the limit (M5), and far more work for a phone.
- A network of middle size (MobileNetV4 medium). It fits into 10 MB only with its numbers cut to 8 bits, and one
  photo would take four to five times as long. It was tried and was not better after the practice it got.
- A second small network that does only the second look. Twice the download, and no better at it.

`evaluation.md` has the scores of all of them, under "What was tried".

**What it costs.** Training has two stages, the teacher first. And the small network cannot get better at shapes than
the one it copies.

**What would undo it.** Phones that run a network on their graphics chip from any browser. Then a large network costs
a download, but hardly any waiting.

**What came of it** (added 2026-12-26, after the training). The lessons did not carry over. On the validation photos the
teacher finds clearly more stretches than any small network, and the small one it taught finds as many as before. So
the first reason above was at least half wrong: what holds the small network back seems to be its size, not its lessons.
Its lens did get better, which made it the best network on the validation photos, so it is the one in use. That may come from
the longer practice. Nobody has trained it equally long without a teacher to find out.
