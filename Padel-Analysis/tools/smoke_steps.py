"""Run every inference lesson on three real court frames, without a display."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import cv2

ROOT = Path(__file__).resolve().parents[1]


def main():
    started = time.perf_counter()
    report = []
    with tempfile.TemporaryDirectory(prefix="padel-smoke-") as temp:
        folder = Path(temp)
        clip = folder / "court.avi"
        source = cv2.VideoCapture(str(ROOT / "videos/highlights_720.mp4"))
        if not source.isOpened():
            raise FileNotFoundError("Supply videos/highlights_720.mp4 first")
        source.set(cv2.CAP_PROP_POS_FRAMES, 400)
        writer = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 25, (1280, 720))
        if not writer.isOpened():
            raise RuntimeError("MJPG encoder is unavailable")
        try:
            for _ in range(3):
                ok, frame = source.read()
                if not ok:
                    raise RuntimeError("Could not read the three source frames")
                writer.write(frame)
        finally:
            source.release()
            writer.release()
        for script in sorted(ROOT.glob("phase_*/*.py")):
            if script.name == "01_train_ball_model.py":
                continue
            step = script.relative_to(ROOT).as_posix()
            output = folder / script.parent.name / script.stem
            command = [
                sys.executable,
                str(ROOT / "run.py"),
                "--step",
                step,
                "--headless",
                "--device",
                "cpu",
                "--video",
                str(clip),
                "--max-frames",
                "3",
                "--output-dir",
                str(output),
            ]
            result = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=180)
            if result.returncode:
                raise RuntimeError(f"{step} failed:\n{result.stdout}\n{result.stderr}")
            metadata = json.loads((output / "run_metadata.json").read_text())
            if metadata["frames_read"] != 3 or metadata["frames_rendered"] != 3:
                raise AssertionError(f"{step}: frame loss: {metadata}")
            picture = cv2.imread(str(output / "last_frame.jpg"))
            if picture is None or picture.shape != (540, 960, 3):
                raise AssertionError(f"{step}: invalid rendered output")
            report.append({"step": step, "frames_read": 3, "frames_rendered": 3, "passed": True})
            print(f"PASS {step}", flush=True)
    destination = ROOT / "results" / "smoke_steps.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(
        json.dumps(
            {
                "input": "source frames 400-402, MJPG re-encode without audio",
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "steps": report,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Passed {len(report)} steps; report: {destination}")


if __name__ == "__main__":
    main()
