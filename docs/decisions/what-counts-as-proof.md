# What counts as proof

Decided 2026-12-25, with two additions on 2026-12-26 before the final test. In use.

**The question.** When may the page say that the model works?

**The choice.** Only for numbers that a script wrote after one final test, under these rules:

1. **Split by person.** Whoever took a test photo has no photo in the training or validation lists.
2. **Full-size photos.** Tests use copies with a longest side of 1,024 pixels or more, and stretch them the way a
   photo program does.
3. **Same shape, same size.** In the stretch test the stretched and the untouched photo are cut so that both files
   have the same shape and the same number of pixels. A tool that only looks at the file scores exactly 0.5.
4. **Sorted before any result.** Which test photos show a room was decided without seeing the lens or an answer.
5. **Once.** Every choice, and every try that failed, was judged on the validation photos. The final test runs
   after the last choice.
6. **Same files for every tool.** The rivals read the very same files. No tool may leave a photo out.
7. **By kind of lens (added).** Half of the test photos come from a phone's main camera. The typical miss is
   also given as an average over four kinds of lens. Otherwise "always say 26 mm" looks like a good tool.

**Why rule 2 was added.** On small photos, traces of the original pixels gave the true shape away. One version
scored 0.855 with their help and 0.780 without (`methods.md`, "The shortcut that had to go").

**What it costs.** Less to boast about, and fewer training photos: a third of the people whose camera noted the lens
are held out.

**What would undo it.** A public test of listing photos with known lenses. It would be the better judge.
