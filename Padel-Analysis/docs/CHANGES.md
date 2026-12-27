# Submission audit and changes

Prepared on 27 December 2026. The original `Padel-Analysis` directory and the
two surrounding project reports remain untouched. The restaurant project is out
of scope. Work was performed in a separate submission copy.

## Inspection

Reviewed all 26 phase scripts, 16 original utility modules, three tools, tracker
YAML, calibration, requirements, setup script, course guide and supplied report.
Inventoried 165 original files outside the virtual environment and bytecode
caches, with sizes and SHA-256 hashes in the local preservation manifest.
Inspected the installed environment, loaded both models in genuine inference,
decoded the local video and read the saved statistics. No dataset or training
run directory was supplied.

## Fixes

- Replaced working-directory import assumptions with script-relative bootstraps and rooted asset paths.
- Centralized automatic CPU/CUDA selection; removed mixed forced GPU/CPU settings.
- Added descriptive missing-asset errors and validation of video format, reference image and court corners.
- Added a headless CLI, frame limits, last-frame export, metadata and protected output directories.
- Fixed ball-demo box selection by index, so the best detection is not redrawn as a grey alternative.
- Fixed silent-video failure in the audio listener and empty-player failure during sound-hit attribution.
- Delayed new-point hit-state resets to the frame being judged.
- Reset final dashboard/overlay per-match totals before the first new-match hit, rather than carrying cumulative totals across matches or discarding that hit.
- Flushed delayed frames on shutdown and recorded incomplete rallies separately.
- Corrected the speed window denominator (12 frames at 25 fps is 0.48 s) and cleared stale speed after a rejected jump.
- Validated court key ordering, finite coordinates and convexity; guarded empty shirt crops and degenerate player-box heights.
- Made dataset merging validate inputs first, reject missing labels/unknown classes/invalid boxes, retain explicit empty negative labels, reject existing output and write portable YAML.
- Prevented training from overwriting existing supplied ball weights and training run folders.
- Bounded calibration seeking and used separate horizontal/vertical click scaling.
- Made demo paths portable, created output directories and flushed the last AAC audio chunk.
- Prevented shutdown-buffer rendering from inflating the displayed inference FPS.

## Organization and cleanup

Kept the requested teaching progression. Added `docs/`, `tests/`, CLI/runtime,
asset manifests, Git attributes and ignore rules. Extracted the repeated heatmap
strip renderer. Ruff removed 19 unused imports in two cleanup passes. Preserved
useful explanation and deliberate repetition between teaching stages.

Excluded the virtual environment, bytecode, empty `notepad` artifact, temporary
files and generated runs from the upload. Retained original statistics under
`docs/original_results/` and separated new verification evidence. Pinned the eight
direct dependencies to versions actually installed and tested; removed unused
`scenedetect`. Simplified setup so it does not install Python or force a CUDA
build. The original setup remains available in the untouched source.

No plaintext credential assignments or machine-specific absolute paths were found
in the original publishable source. The merger previously wrote an absolute
machine path into its generated YAML; that behavior was removed. Model/video
binaries and the personal academic report are excluded from the upload.

## Evidence and attribution

The HTML guide contains inherited training and performance claims, including
mAP50 0.685. Every guide page now identifies this as archived teaching material.
Those claims were not independently reproduced and are not new submission results.
Existing images and explanatory material are preserved. The original AGENTS file
identifies the project as CVZone course material; no new ownership or license
claim is made. See `PROVENANCE.md` and `VALIDATION.md`.
