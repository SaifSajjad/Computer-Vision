"""Run a course step with portable paths, CPU/GPU selection and bounded testing."""

import argparse
import os
from pathlib import Path
import runpy


def main():
    root = Path(__file__).resolve().parent
    steps = sorted(
        p.relative_to(root).as_posix() for p in root.glob("phase_*/*.py") if p.name != "01_train_ball_model.py"
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", choices=steps, default="phase_4/08_video_overlay.py")
    parser.add_argument("--video", type=Path, help="1280x720, 25 fps video matching the court calibration")
    parser.add_argument("--device", default="auto", help="auto, cpu, or CUDA device index (e.g. 0)")
    parser.add_argument("--headless", action="store_true", help="Save the last view without opening windows")
    parser.add_argument(
        "--max-frames", type=int, default=0, help="Stop after N input frames; 0 processes the full video"
    )
    parser.add_argument("--output-dir", type=Path, help="New empty directory; default is a timestamped results folder")
    args = parser.parse_args()
    if args.max_frames < 0:
        parser.error("--max-frames cannot be negative")
    os.environ.update(
        PADEL_DEVICE=args.device, PADEL_HEADLESS=str(int(args.headless)), PADEL_MAX_FRAMES=str(args.max_frames)
    )
    if args.video:
        os.environ["PADEL_VIDEO"] = str(args.video.resolve())
    if args.output_dir:
        output = args.output_dir.resolve()
        if output.exists() and (not output.is_dir() or any(output.iterdir())):
            parser.error("--output-dir must be absent or empty to preserve previous results")
        os.environ["PADEL_OUTPUT"] = str(output)
    # Import after setting options; course scripts share this single runtime instance.
    from utils import runtime

    try:
        runpy.run_path(str(root / args.step), run_name="__main__")
        metadata = runtime.save_run_metadata()
        print(f"Completed: {metadata['frames_read']} input frames, {metadata['frames_rendered']} rendered frames")
        print(f"Results: {runtime.OUTPUT}")
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
