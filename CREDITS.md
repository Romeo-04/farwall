# Credits

Farwall stands on work by other people. The licence texts that must travel with the site are in
`web/public/licences.txt`; the photos are counted in `docs/data-card.md`.

## Photos

| What | From | Licence |
|---|---|---|
| The three example photos on the site: *Brown Photostudio 02*, *Christmas Photo Studio 07*, *Studio Country Hall* | Sergej Majboroda, [Poly Haven](https://polyhaven.com) | CC0 |
| Photos for practice and testing | Volunteers of [Wikimedia Commons](https://commons.wikimedia.org) | Each photo its own, mostly CC BY-SA and CC BY |
| Photos for practice and testing | People on Flickr, found through [Open Images](https://storage.googleapis.com/openimages/web/index.html) | Listed as CC BY 2.0; the labels are by Google, CC BY 4.0 |
| 360° photos for practice | [Poly Haven](https://polyhaven.com), and Wikimedia Commons through the list of [CommonsPano](https://huggingface.co/datasets/LiteCalib/CommonsPano) | CC0, and each photo its own |

Only the three example photos are passed on. The others stay on the computer where the model is trained.
`ml/results/test-photos.json` links every photo of the final test to its page, where its author is named.

## Networks

| What | Used for | Licence |
|---|---|---|
| MobileNetV4 small ([Qin and others, 2024](https://arxiv.org/abs/2404.10518)), weights from [timm](https://huggingface.co/timm/mobilenetv4_conv_small.e2400_r224_in1k) by Ross Wightman | Where the model started from | Apache-2.0 |
| DINOv2 small ([Oquab and others, 2023](https://arxiv.org/abs/2304.07193)), weights from [timm](https://huggingface.co/timm/vit_small_patch14_dinov2.lvd142m) | Where the teacher started from. The teacher is not on the site | Apache-2.0 |
| ResNet-18 of [Places365](https://github.com/CSAILVision/places365) | Sorting practice photos into rooms and other pictures | Weights CC BY, code MIT |

## The tools Farwall is compared with

| What | Licence |
|---|---|
| LiteCalib ([Kocur and others, 2026](https://arxiv.org/abs/2611.36291)), [code](https://github.com/kocurvik/litecalib) | Apache-2.0 |
| GeoCalib ([Veicht and others, 2024](https://arxiv.org/abs/2409.06704)), [code](https://github.com/cvg/GeoCalib) | Code Apache-2.0, weights CC BY 4.0 |

They were made to find the lens and the direction of the camera. Neither promises to find a stretched photo, so
missing one is no fault of theirs.

## Software

| What | Used for | Licence |
|---|---|---|
| [three.js](https://threejs.org) | The 3D room | MIT |
| [ONNX Runtime](https://onnxruntime.ai) | Running the model, in Python and in the browser | MIT |
| [Science Gothic](https://github.com/googlefonts/science-gothic), through [Fontsource](https://fontsource.org) | The typeface | OFL 1.1 |
| [Blender](https://www.blender.org) | Building the room and painting its light | GPL; pictures and models made with it are free of it |
| PyTorch, torchvision, timm, OpenCV, NumPy, Pillow, Vite, Vitest, TypeScript, glTF Transform | Training, testing and building | Their own open licences |

The room, its furniture and its pictures were made for this project by the scripts in `scene/`. No image
generator was used.
