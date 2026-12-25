# The model runs in the visitor's browser

Decided 2026-12-25. In use.

**The question.** Where does the model run, and who sees the photo?

**The choice.** On the visitor's device, in a worker of our own, with ONNX Runtime compiled for the browser. There
is no server that could receive a photo. The built pages also tell the browser to refuse every address but
their own.

**Why.** People check photos of places they may live in. "Your photo stays on your device" is worth more as a fact
about how the site is built than as a promise in a policy. It also costs nothing to run.

**Not chosen.**

- A server with a larger model. It would read better, and it would have to receive people's photos.
- Several threads. They need two special headers from the host, and a phone gains little from them.

**What it costs.** The model must stay below 10 MB, and the program that runs it is larger than the model: 14.8 MB,
or 3.9 MB when the host compresses it. The first reading of a visit waits for both.

**What it asks from the host.** Compress the `.wasm` file, and send the security rule as a header as well. A rule
that is written into a page does not reach its workers. `going-online.md` has the lines to copy.

**What would undo it.** A model that needs much more than 10 MB to be useful.
