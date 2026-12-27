# Going online

The website is not online. Its code and the model have been public on
[GitHub](https://github.com/Romeo-04/farwall) since 27 December 2026. This page is the list for the day somebody says
yes to the website. It has been tried on a small host that runs only during the page checks (`web/checks/host.mjs`)
and behaves as described here. **It has not been tried on a real one.**

## What gets copied

```sh
cd web
npm ci
npm run build        # writes web/dist
npm run check:page   # uses web/dist as a visitor does, in a real browser
```

`web/dist` is the whole product: about 50 plain files, 23 MB. There is no server program, no database, no
account and no key. Any host for plain files will do.

## What the host must do

| What | Why | If it does not |
|---|---|---|
| Send the headers in `web/dist/_headers` | They forbid the part that reads the photo to talk to any address but the site's own | Everything works and nothing is sent, but for that part it is only the code that keeps the promise, no longer the browser |
| Compress `.wasm`, `.js`, `.css` and `.html` | The runtime of the model is 14.8 MB, and 3.8 MB when compressed | The first photo has to wait more than twice as long for its data |
| Say `application/wasm` for `.wasm` | The browser can then prepare the runtime while it loads | It works, more slowly |
| Take files of 15 MB | The runtime is one file | The checker cannot read a photo |
| Use `https` | A photo page without it looks unsafe, and browsers switch features off | |

Cloudflare Pages and Netlify read a file named `_headers` by themselves, says their documentation
([Cloudflare](https://developers.cloudflare.com/pages/configuration/headers/),
[Netlify](https://docs.netlify.com/manage/routing/headers/)). Cloudflare also compresses `application/wasm` and
takes files up to 25 MB. The documentation of GitHub Pages says nothing about headers of one's own, so expect the
first row to be missing there.

### Why the reader needs a rule of its own

Both pages carry their rule inside them: the build writes a `Content-Security-Policy` into the HTML
(`onlyOurOwn` in `web/vite.config.ts`). But the photo is read by a second program, a worker, and a worker
does not take over the rule of its page. Its rule has to arrive with its own file. Files in `assets/` that
are no workers ignore the header, so it is safe to send it with all of them.

The check "P1 … neither the page nor its reader may ask strangers" fails when this header is missing.

## Steps

1. **A yes from the owner**, with the name of the host and the address. It costs nothing on the free
   plans, but it makes the site public.
2. In `web/index.html`, write the full address in front of `stills/share.jpg` in the line `og:image`. Many
   sites that preview links do not follow a short one.
3. If the site gets a subfolder, `https://…/farwall/`, change `/assets/*` in `web/public/_headers` to
   `/farwall/assets/*`. Everything else uses relative addresses and needs no change.
4. Build and check, as above.
5. Copy `web/dist`.

## Check it there

Open the address in a private window, then:

- [ ] Turn the internet off after the checker says "Ready." and read a photo. It must work.
- [ ] In the browser's network list, `reader.worker-….js` came with a `content-security-policy` header.
- [ ] The `.wasm` file came compressed: much less was transferred than its size.
- [ ] A shared link shows the picture.
- [ ] Both pages on a real phone, one iPhone and one Android. Only Chrome on a computer has been tried so far.

## Settle before the website is online

- **The licence of the model.** The code is under the MIT licence (`LICENSE`), which the owner confirmed on
  27 December 2026. The photos behind the model are listed in `data-card.md`, many of them under licences that ask for
  credit or for sharing alike. None of them is on the site. Whether a trained model counts as a copy of its photos is
  not settled law, and nobody with legal training has looked at it. The model file is public in the repository already,
  so this question is open now, not only when the website starts.
- **The name.** Free on PyPI and npm when it was chosen. Nobody has searched the trademark registers.

## A new model later

The README lists what to run after an export. Then build, check and copy as above. The model's file name contains a
fingerprint of its content, so no browser mixes an old model with a new page. Leave the old files online for a day,
for people who still have the old page open.
