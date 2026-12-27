# Local assets and GitHub sizes

The upload contains source, calibration, guide images and reviewed result evidence.
Supply these three files locally before running inference; they remain ignored by Git.

| File | Bytes | MiB | Use |
|---|---:|---:|---|
| `models/yolo11n.pt` | 5,613,764 | 5.354 | COCO person detector |
| `models/ball_yolo11n.pt` | 5,537,026 | 5.281 | Custom one-class ball detector |
| `videos/highlights_720.mp4` | 85,327,616 | 81.375 | Supplied broadcast input |

SHA-256 checksums are in [`assets_manifest.json`](assets_manifest.json).
Both models were loaded successfully for CPU inference. The ball model is not a generic COCO model.
No authorized remote download location was supplied, so no replacement URL is invented.
The original local project remains the source of these assets; copy the `models/*.pt` and
`videos/highlights_720.mp4` files into the same relative paths after extracting the upload.

GitHub warns for regular Git files above 50 MiB and blocks files above 100 MiB.
The video exceeds the warning threshold but is below the hard limit. Each weight is below both.
All three are deliberately excluded to keep the source submission small and avoid publishing
assets with unresolved provenance. If authorized distribution is arranged, use a separate release
or Git LFS and document that location. No LFS pointer is included without its corresponding asset.

Source: [GitHub large-file documentation](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).

## Training datasets

No dataset or training logs were present. To train, provide both authorized YOLO detection exports:

```text
datasets/ball/padel-ball/{train,valid,test}/{images,labels}/
datasets/ball/detection-balls/{train,valid,test}/{images,labels}/
```

`padel-ball` class 0 is mapped to ball; `detection-balls` classes 0 and 1 are both mapped to ball,
preserving the original merger behavior. This conflates inactive balls and balls in play; trajectory
filtering handles that distinction heuristically. Include empty label files for genuinely negative images.
The merger requires each split and rejects missing labels or existing output. It does not detect
cross-source duplicates or train/test leakage; review exports before scientific evaluation.

The training script retains 100 epochs, patience 20, image size 640, batch 16 and four workers.
Inference retains image size 1280. Training was not rerun; no training scores are claimed.
