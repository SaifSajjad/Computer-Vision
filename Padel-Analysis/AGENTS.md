# Padel Analysis: contributor guide

This is a refactored copy of the supplied CVZone-style teaching project. Preserve
attribution and the standalone four-phase progression. Use simple, beginner-friendly
helpers and comments that explain why. Core detection/tracking/statistics thresholds
should not change without evidence and regression tests.

- Read README.md and docs/ARCHITECTURE.md before changing workflow.
- Use utils/runtime.py for paths, device selection, bounded capture and display.
- Do not add hardcoded machine paths or force a CUDA device.
- Keep originals in docs/original_results immutable; new outputs belong in results/.
- Do not claim archived guide performance figures as independently reproduced results.
- Tests: python -m unittest discover -s tests -v
- Real-asset smoke check: python tools/smoke_steps.py
- Static checks: python -m ruff check . and python -m ruff format --check .
- The application is tuned for 1280x720 at 25 fps and the supplied fixed-camera calibration.
- Read pixels for appearance before drawing overlays.
- Handle frame delays and match resets on the delayed timeline; preserve all real tail frames.
- Missing audio must use path fallback. Missing model weights must produce a clear error.
- Weights, datasets, videos, environments and generated results are ignored by Git.
- Do not push to GitHub without explicit user approval.
