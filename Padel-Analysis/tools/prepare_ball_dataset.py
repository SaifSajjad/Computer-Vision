"""Merge local Roboflow YOLO exports; never download or overwrite data."""

import argparse
import json
from pathlib import Path
import shutil

SOURCES = {"padel-ball": {0: 0}, "detection-balls": {0: 0, 1: 0}}
SPLITS = ("train", "valid", "test")
EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def prepare(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError(f"Output already exists; choose a new directory: {output}")
    # Validate before writing. Missing labels are not assumed to be negatives.
    records, counts = [], {}
    for source, class_map in SOURCES.items():
        for split in SPLITS:
            folder = root / source / split
            images = sorted(p for p in (folder / "images").glob("*") if p.suffix.lower() in EXTENSIONS)
            if not images:
                raise FileNotFoundError(f"No images in {folder / 'images'}")
            counts[f"{source}/{split}"] = len(images)
            stems = set()
            for image in images:
                if image.stem in stems:
                    raise ValueError(f"Duplicate image stem: {image.stem}")
                stems.add(image.stem)
                label = folder / "labels" / f"{image.stem}.txt"
                lines = []
                for line in label.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    parts = line.split()
                    if len(parts) != 5 or int(parts[0]) not in class_map:
                        raise ValueError(f"Invalid YOLO detection label in {label}")
                    values = [float(v) for v in parts[1:]]
                    if not all(0 <= v <= 1 for v in values) or min(values[2:]) <= 0:
                        raise ValueError(f"Invalid normalized bounding box in {label}")
                    parts[0] = str(class_map[int(parts[0])])
                    lines.append(" ".join(parts))
                records.append((image, source, split, "\n".join(lines)))
    for split in SPLITS:
        (output / split / "images").mkdir(parents=True)
        (output / split / "labels").mkdir()
    for image, source, split, label in records:
        stem = f"{source}_{image.stem}"
        shutil.copy2(image, output / split / "images" / (stem + image.suffix))
        (output / split / "labels" / f"{stem}.txt").write_text(label, encoding="utf-8")
    # Paths are relative to this YAML, so the dataset can move between computers.
    (output / "data.yaml").write_text(
        "train: train/images\nval: valid/images\ntest: test/images\nnc: 1\nnames: [ball]\n", encoding="utf-8"
    )
    (output / "merge_counts.json").write_text(json.dumps(counts, indent=2), encoding="utf-8")
    return counts


def main():
    base = Path(__file__).resolve().parents[1] / "datasets" / "ball"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=base)
    parser.add_argument("--output", type=Path, default=base / "merged")
    args = parser.parse_args()
    for split, count in prepare(args.input_root, args.output).items():
        print(f"{split}: {count} images")


if __name__ == "__main__":
    main()
