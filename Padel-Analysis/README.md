# Padel Analysis - Computer Vision

An educational pipeline for analyzing padel broadcast footage with YOLO11,
BoT-SORT, court geometry and audio-assisted hit detection. It builds from person
detection to a combined player/ball overlay through four teaching phases.

This is a cleaned submission of the supplied project. Original course material
is credited in [provenance](docs/PROVENANCE.md). Algorithm outputs are estimates;
no independently annotated accuracy benchmark is available.

## Features

- Detect people, filter by court boundaries and suppress duplicate boxes.
- Track four player IDs, assign teams and use appearance clues after camera cuts.
- Estimate distance, speed, court occupancy, positional regions and teammate spacing.
- Track a custom-model ball, confirm short gaps and infer hits from sound or trajectory.
- Estimate rally boundaries and render a stats dashboard, broadcast view or video overlay.
- Run headlessly with frame limits and save JSON, a last-frame image and run metadata.

## Structure

```text
Padel-Analysis/
  run.py                     # shared CLI; final overlay by default
  phase_1/                   # detection and court geometry (6 lessons)
  phase_2/                   # tracking and identity (5 lessons)
  phase_3/                   # player statistics (7 lessons)
  phase_4/                   # training and ball/match analysis (8 lessons)
  utils/                     # reusable algorithms, renderers and runtime
  tools/                     # calibration, dataset merge, demo and smoke checks
  tests/                     # model-free regression tests
  docs/                      # architecture, audit, assets and validation evidence
  guide/                     # inherited HTML teaching guide, labeled as archival
  models/                    # local weights, excluded from Git
  videos/                    # local source footage, excluded from Git
  results/                   # generated runs, excluded from Git
  court_points.json          # named corners for the supplied camera
  court_reference.jpg        # matching reference image
```

Read [architecture](docs/ARCHITECTURE.md) for the workflow, thresholds and known
assumptions, and [changes](docs/CHANGES.md) for the audit.

## Installation

Tested on Windows with **Python 3.14.5**, CPU PyTorch, and the exact direct
dependency versions in `requirements.txt`. Other Python/OS/GPU combinations and
a fresh installation of these pins have not been verified. The existing tested
environment passed `pip check`. Use a separate virtual environment:

```powershell
cd Computer-Vision/Padel-Analysis
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Windows users can instead run `setup.bat` after installing Python. On macOS/Linux,
use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`; that platform path
is conventional but was not tested here. GUI runs require an OpenCV-capable desktop.

Supply the local assets described in [ASSETS.md](docs/ASSETS.md). The upload does
**not** include model weights, training datasets or match video. Missing assets
produce an explicit error; the application does not download a replacement model.

## Run

```powershell
# Final overlay, auto-select CUDA if available, otherwise CPU; Q quits.
.\.venv\Scripts\python.exe run.py

# Repeat the bounded 44-second-input verification on CPU.
.\.venv\Scripts\python.exe run.py --headless --device cpu --max-frames 1100

# Select an earlier lesson or a dashboard.
.\.venv\Scripts\python.exe run.py --step phase_1/01_people_detection.py
.\.venv\Scripts\python.exe run.py --step phase_4/07_broadcast_view.py

# Explicit output path must be new or empty.
.\.venv\Scripts\python.exe run.py --headless --max-frames 100 --output-dir results/my-check
```

Use `python run.py --help` for all lesson choices. Direct execution of a lesson
also works, e.g. `python phase_1/01_people_detection.py`. Asset paths resolve from
the project directory even when the script is launched elsewhere. `--video`
accepts a user-supplied path; `--device 0` requires a functioning CUDA PyTorch build.

Input must be **1280 x 720 at 25 fps**, with camera geometry matching the calibration.
For a new camera, run `python tools/select_court_points.py` on the selected video
(set `PADEL_VIDEO` for direct tools) and save both corners and reference. Back up
the supplied calibration before replacing it. Different resolutions/rates require
retuning the frame/pixel thresholds and are rejected by the lesson runtime.

The default output is `results/<timestamp>/`. Phase 3 writes heatmaps and/or
`match_stats.json`; Phase 4 final views write `full_match_stats.json`. The CLI
adds `run_metadata.json` and, with `--headless`, `last_frame.jpg`. A headless run
does not export a full annotated video. The existing optional
`python tools/record_demo.py overlay` records preset source segments with audio;
its full encoding workflow was not run during validation.

## Training and tests

Training is optional and requires separately supplied YOLO dataset exports:

```powershell
.\.venv\Scripts\python.exe tools/prepare_ball_dataset.py
.\.venv\Scripts\python.exe phase_4/01_train_ball_model.py

.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools/smoke_steps.py
```

The merger validates inputs and refuses to overwrite an output dataset. Training
preserves existing supplied ball weights and uses a new run directory. Actual
training, validation mAP and the original dataset counts were not reproduced.
Install `requirements-dev.txt` to run `python -m ruff check .`.

## Results and limitations

The original partial result is preserved at
[`docs/original_results/full_match_stats.json`](docs/original_results/full_match_stats.json):
player hits 4/1/3/2, distances 26/17/21/16 m, and zero completed rallies.
Its source frame range was not recorded; it is not a full-match benchmark.

A new CPU run processed and rendered the first **1,100 frames** (44 seconds of
input): 17 player-attributed hits, one unattributed hit, one completed 13-shot
rally and a separate five-shot unfinished rally. These observations verify
execution, not correctness against manual labels. See [VALIDATION.md](docs/VALIDATION.md)
for exact tests, environment, evidence and exclusions.

The complete 15-minute clip, training, CUDA and interactive calibration were not
tested end to end. Camera edits, occlusions, similar clothing and ambiguous sound
can produce wrong identities or hits. Winners/errors and reliable serve detection
are not implemented. Historical guide mAP/FPS figures are not new test results.

## GitHub submission

Copy this folder under `Computer-Vision/Padel-Analysis`. See
[GITHUB.md](docs/GITHUB.md) for exact PowerShell/Git commands. The source video is
81.38 MiB; GitHub warns above 50 MiB and blocks regular Git files above 100 MiB.
Weights and media are excluded from the upload. See
[GitHub's file-size documentation](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).

No GitHub push was performed. Review this version and resolve the provenance
details in `docs/PROVENANCE.md` before approving publication.
