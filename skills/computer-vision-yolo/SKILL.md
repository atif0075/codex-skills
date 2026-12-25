---
name: computer-vision-yolo
description: Trains, evaluates and deploys Ultralytics YOLO models (YOLO26, YOLO11) for object detection, instance segmentation, pose and classification - dataset YAML and label format checks, train/val/test splits without leakage, transfer learning, mAP50-95 and per-class analysis, confidence thresholds, and export to ONNX, TensorRT, CoreML or OpenVINO with accuracy and latency verification. Use when asked to train a custom detector, fix poor mAP, convert labels to YOLO format, run inference on images or video, or deploy a YOLO model to an edge device.
license: MIT
---

# Computer vision with YOLO

Done well means: labels are verified before training, validation images come from
different scenes than training images, the model beats the pretrained baseline on a
held-out set with per-class numbers, and the exported model matches PyTorch accuracy on
the target device at the required latency.

## Check first

1. Licensing: Ultralytics code and weights are AGPL-3.0. Closed-source or SaaS use needs
   an Ultralytics Enterprise license or a differently licensed model. Raise this with
   the user before building a product on it.
2. Read `AGENTS.md`, the existing `data.yaml`, and `pip show ultralytics` for the version.
   YOLO26 (January 2026, NMS-free end to end) needs a recent `ultralytics`; YOLO11 works
   on older releases.
3. Hardware: GPU (`nvidia-smi`), Apple `mps`, or CPU. Note the deployment target too
   (Jetson, phone, CPU server), since it decides model size and export format.

Installing `ultralytics` and downloading pretrained weights need network; in a Codex
sandbox ask for approval or place `.pt` files locally first.

## Dataset layout and labels

```
datasets/parts/
  images/{train,val,test}/*.jpg
  labels/{train,val,test}/*.txt     # same stem as the image
```

```yaml
# data.yaml
path: datasets/parts
train: images/train
val: images/val
test: images/test
names:
  0: scratch
  1: dent
  2: missing_screw
```

Label lines (normalized 0-1, relative to image width/height):

- Detection: `class cx cy w h`
- Segmentation: `class x1 y1 x2 y2 ... xn yn` (polygon, at least 3 points)
- Pose: `class cx cy w h` followed by keypoints `x y v` per keypoint (`kpt_shape` in YAML)
- Images with no objects: keep them with an empty or missing label file (they teach "background").

Validate before every training run (stdlib only):

```bash
python3 scripts/check_yolo_labels.py datasets/parts/data.yaml
```

It checks every split for missing or orphan label files, out-of-range coordinates,
unknown class ids, malformed polygons, zero-area boxes and duplicate boxes, prints
per-split class counts, and exits non-zero on errors.

## Split without leakage

- Split by source (video, camera, site, day), not by frame. Consecutive video frames in
  both train and val inflate mAP and hide failures.
- Keep a test split that is never used for early stopping or threshold tuning.
- Every class needs real presence in val; under about 50 instances the per-class AP is noise.

## Train

```bash
yolo detect train data=datasets/parts/data.yaml model=yolo26s.pt \
  epochs=150 imgsz=640 batch=-1 patience=30 seed=0 project=runs name=parts-s
```

```python
from ultralytics import YOLO

model = YOLO("yolo26s.pt")                     # or yolo11s.pt on older ultralytics
results = model.train(data="datasets/parts/data.yaml", epochs=150, imgsz=640,
                      batch=-1, patience=30, seed=0, project="runs", name="parts-s")
```

| Decision | Default | Change when |
|---|---|---|
| Model size | `s` | Edge CPU: `n`; accuracy matters and GPU available: `m` or `l` |
| `imgsz` | 640 | Small objects (under about 16 px): 960-1280, and accept slower inference |
| `batch` | `-1` (auto, about 60% GPU memory) | Multi-GPU: fixed batch with `device=0,1` |
| Pretrained weights | COCO checkpoint | Always start from pretrained unless the domain is truly alien (and even then, try it) |
| Augmentation | Defaults | Disable `fliplr=0.0` when left/right carries meaning (text, arrows) |
| Epochs | 100-300 with `patience` | Val mAP still rising at the end: extend |

Task variants: `yolo segment train ... model=yolo26s-seg.pt`, `yolo pose train ... model=yolo26s-pose.pt`,
`yolo classify train data=<folder> model=yolo26s-cls.pt`.

## Evaluate

```bash
yolo detect val model=runs/parts-s/weights/best.pt data=datasets/parts/data.yaml split=test
```

- Report mAP50-95 (primary), mAP50, precision and recall overall and per class.
- Read `confusion_matrix.png` and the val prediction mosaics; look at the worst images.
- Compare against the untuned pretrained baseline only on shared classes, and against
  the previous production model on the same test split.

| Symptom | Likely cause / fix |
|---|---|
| High train, low val mAP | Leakage-free split now exposes overfitting: more varied data, stronger aug, smaller model |
| One class far worse | Too few or inconsistent labels; review 50 of its labels by hand |
| Many false positives on background | Add background images (10% of set) from deployment scenes |
| Small objects missed | Larger `imgsz`, tiling at inference (SAHI-style), check labels exist for small instances |
| mAP fine, product feels bad | Wrong operating threshold: tune `conf` per use case on the val set |

## Inference

```python
model = YOLO("runs/parts-s/weights/best.pt")
for r in model.predict(source="line2.mp4", conf=0.35, iou=0.5, stream=True, device=0):
    boxes = r.boxes.xyxy.cpu().numpy(); cls = r.boxes.cls.cpu().numpy(); score = r.boxes.conf.cpu().numpy()
```

Use `stream=True` for video and folders to avoid holding all results in memory. Tracking:
`model.track(source=..., tracker="bytetrack.yaml")`.

## Export and deploy

| Target | Format | Command |
|---|---|---|
| CPU server, cross-platform | ONNX | `yolo export model=best.pt format=onnx imgsz=640` |
| NVIDIA GPU / Jetson | TensorRT | `format=engine half=True` (build on the target GPU) |
| Intel CPU | OpenVINO | `format=openvino` (`int8=True data=data.yaml` to calibrate) |
| iOS / macOS | CoreML | `format=coreml nms=True` |
| Android / edge TPU | TFLite | `format=tflite int8=True data=data.yaml` |

After export, validate the exported file on the test split: `yolo val model=best.onnx data=data.yaml`.
INT8 exports can lose several mAP points; accept only with the measured number. Benchmark
latency on the actual device with the real input size and batch 1, including pre- and
post-processing.

## Gotchas

- Class ids in labels must match the order in `names`; merging datasets with different
  orders silently mislabels everything.
- Ultralytics caches labels (`*.cache`); after editing labels delete the cache files.
- EXIF rotation: phone images may display rotated relative to labels; check a few overlays.
- `imgsz` at inference should match training; mismatches shift accuracy noticeably.
- Faces, license plates and people in images are personal data; confirm consent and
  retention rules before collecting or uploading datasets, and before any hosted training.

## Report template

```markdown
**Model:** yolo26s, ultralytics x.y, imgsz 640, 150 epochs (best at 118) | **License:** AGPL noted to user
**Data:** 4,820 train / 960 val / 1,010 test images, split by production line; checker clean
**Test:** mAP50-95 0.612, mAP50 0.874 | scratch 0.66, dent 0.58, missing_screw 0.60
**Operating point:** conf 0.35 -> precision 0.91, recall 0.86 (val-tuned)
**Export:** TensorRT FP16 on Jetson Orin NX: mAP50-95 0.609, 14 ms/frame end to end
```
