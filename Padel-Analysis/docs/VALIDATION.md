# Validation record - 27 December 2026

Tests were run against the supplied local video and both supplied weights on
Windows, Python 3.14.5, CPU. The exact dependency versions are recorded in
[`validation/environment.json`](validation/environment.json). CUDA was unavailable.
No results were fabricated or inferred from the original course's performance claims.

| Check | Observed result |
|---|---|
| Regression suite | 18 tests passed; includes three final-view match-boundary subcases |
| Lesson smoke suite | All 25 inference lessons passed; three real court frames each, silent MJPG fixture |
| Final overlay integration | First 1,100 source frames read and 1,100 frames rendered, with original audio decoded |
| Short startup/tail check | 100 source frames read and rendered; no delayed-frame loss |
| Ball rendering fix / auto device | Three input frames rendered; auto device resolved to CPU |
| Dependency consistency | `pip check`: no broken requirements |
| Static checks | Ruff F-series lint and format check passed; Python compilation passed |
| Preservation | SHA-256 unchanged for all 165 original non-environment, non-bytecode files |
| Model inspection | Person: 80 classes, class 0 person, 2,624,080 parameters; ball: one class, 2,604,883 parameters |
| Sensitive text / local user paths | No matches in publishable text using common credential-assignment and absolute-user-path patterns |

## Reproduce

From the project root, using an environment with `requirements.txt` installed:

```powershell
python -m unittest discover -s tests -v
python tools/smoke_steps.py
python run.py --headless --device cpu --max-frames 1100
python -m pip check
python -m compileall -q phase_1 phase_2 phase_3 phase_4 utils tools tests run.py
# After installing requirements-dev.txt:
python -m ruff check .
python -m ruff format --check .
```

The smoke tool takes source frames 400-402, creates a temporary 1280x720/25 fps
MJPG clip without audio, launches each lesson in a separate process from outside
the project directory, and verifies exit status, exact input/output frame counts
and a readable 960x540 rendered image. It skips model training. Three frames
exercise startup, inference and rendering, not long-term identity accuracy.

The regression suite tests court ordering/geometry, missing-player reassignment,
team constraints, speed timing and jump rejection, unsettled-frame exclusion,
region/rope thresholds, Kalman gaps, missing audio, empty crops/player candidates,
delayed point reset, per-match first-hit preservation, rally timeout and dataset
validation/remapping. One early test fixture incorrectly left two player slots
uninitialized; it was corrected to initialize all four before testing reassignment.

## Genuine integration output

[`validation/full_match_stats.json`](validation/full_match_stats.json) contains:

| Player | Attributed hits | Estimated distance (m) | Estimated top speed (m/s) |
|---|---:|---:|---:|
| P1 | 6 | 42 | 5.5 |
| P2 | 3 | 36 | 4.4 |
| P3 | 4 | 43 | 4.2 |
| P4 | 4 | 33 | 3.5 |

There is one additional hit with no player attribution. The run records one
completed 13-shot rally and five shots in an unfinished rally. The total is
consistent: 17 attributed + 1 unattributed = 13 completed + 5 unfinished shots.
The source interval is frames 0-1099, covering 44 seconds, not a full match.

![Final frame of the verified CPU run](validation/last_frame.jpg)

The final overlay was visually inspected. Its panels, four player tags, court map
and ball trail rendered. The wall-clock measurement in
[`run_metadata.json`](validation/run_metadata.json) includes startup and rendering
and was collected while other checks ran. It is not a controlled performance
benchmark. The on-screen FPS is a smoothed processing rate, not input frame rate.

Evidence: [unit output](validation/unit_tests.txt),
[lesson results](validation/smoke_steps.json),
[dependency check](validation/dependency_check.txt),
[static checks](validation/static_checks.txt), and
[source hashes](validation/source_hashes.json). Source hashes identify the final
Python files; the ball-only rendering correction received an additional bounded
run after the lesson suite. It does not affect the final overlay results.

## Not verified

- No manual labels: no precision, recall, mAP, hit accuracy, ID accuracy or distance/speed error is claimed.
- The complete 22,500-frame video was not processed. Long-term identity continuity and multiple real match boundaries remain unvalidated; boundary accounting has synthetic regression coverage.
- No datasets or training logs were supplied; no training or fresh validation run was possible.
- GPU execution, a fresh dependency installation, non-Windows systems, interactive calibration and full demo encoding were not tested.
- Silent-video fallback is tested for execution, not accuracy. Audio assumes aligned video/audio starts; arbitrary timestamp offsets are not corrected.
- End-of-input drains real frames using missing future observations; late hit decisions lack full look-ahead. Open rallies remain explicitly unfinished.
- The source guide's mAP50 0.685 and timing figures are inherited claims. The original saved JSON is a different partial run and is preserved separately, not used as ground truth.

The existing environment was reused, so successful tests do not prove that every
future installation will resolve the pinned versions. Secret-pattern checks are
a limited text review, not a formal security audit; excluded binaries were not
claimed to be sanitized. No GitHub upload has occurred.
