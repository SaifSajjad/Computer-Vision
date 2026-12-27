# Architecture

The four phases are deliberately standalone teaching scripts. They build toward
`phase_4/08_video_overlay.py`; `run.py` selects and executes a lesson. Shared logic
lives in `utils/`. Repetition that explains progression between lessons is retained.

```mermaid
flowchart LR
    V[25 fps broadcast video] --> C[Court-view comparison]
    C --> P[YOLO person detector and BoT-SORT]
    P --> F[Court filtering and duplicate removal]
    F --> I[Four player IDs, teams, appearance matching]
    I --> H[Homography: image feet to court metres]
    H --> S[Movement, heatmaps, zones, rope]
    C --> B[Ball YOLO and Kalman track]
    B --> D[Delayed gap confirmation]
    A[Source audio] --> K[Sound clicks and hit attribution]
    D --> K
    I --> K
    K --> R[Rally state]
    S --> O[Dashboard or overlay and JSON]
    R --> O
```

| Component | Responsibility |
|---|---|
| `run.py`, `utils/runtime.py` | CLI, rooted paths, device selection, validated video capture, headless display, run metadata and cleanup |
| `court.py`, `top_down.py` | Named court corners, normalized grayscale layout comparison, projective transform onto a 10 x 20 m court |
| `duplicates.py` | Confidence-ranked suppression using intersection divided by the smaller box area |
| `players.py`, `teams.py`, `teammates.py` | Four IDs, Hungarian reassignment, side constraints, LAB shirt colors and HSV body-part histograms |
| `pipeline.py` | `PlayerFinder`: court view, player detections, identity and camera-cut flags |
| `stats.py` | Smoothed distance/speed, occupancy heatmaps, positional regions, teammate spacing |
| `ball_track.py`, `ball_kinks.py` | Kalman tracking, short-gap prediction, fitted direction changes |
| `sounds.py`, `hits.py` | PyAV audio decoding, spectral click heuristics, delayed player attribution; path fallback without audio |
| `rally.py` | Start at a detected hit; end on timeout or camera departure |
| `buffers.py` | Drain real delayed frames at shutdown without inventing future detections |
| `dashboard.py`, `broadcast.py`, `youtube_view.py` | OpenCV renderers; shared heatmap strip helper |

## Timing and counting

The supplied clip is 1280 x 720, 25 fps, 22,500 frames (900 seconds). Pixel gates,
frame-based delays and calibration are specific to that format. Runtime rejects
other sizes or rates instead of silently reporting incorrect timing. A new camera
requires new corners and a matching reference image even at the same resolution.

Only main-camera frames pass the layout score threshold (0.5). Movement and
positional statistics require settled identities. Ball/hit observations also use
the existing heuristic player assignments; they are not certified identities.
The identity code treats a return to the court as a new point, and an absence
longer than 13 seconds as a new match. These are broadcast heuristics, not score recognition.

Ball-gap buffering delays output by 9 frames; hit judgment adds 12 frames. Match
statistics reset on the delayed frame before its first hit is counted. The final
21 real frames are drained at end-of-input; unknown future observations are
represented as missing. Late hits may be less reliable without full look-ahead.
An active rally at shutdown is saved as `unfinished_rally_shots`, not included
among completed rallies.

The retained numeric thresholds in `utils/stats.py` are: net zone under 6 m;
ideal region 2.25 through 5.5 m from the net; good teammate gap 2.75 through
5.5 m. Older guide text uses different values. Distance uses an EMA and rejects
raw jumps above 0.4 m/frame. Speed uses the actual elapsed frames in its window.

## Limits

- No ground-truth accuracy evaluation, winners/errors classification or verified serve detection.
- Highlight edits, similar outfits, occlusions and camera changes can break identity or hit attribution.
- Camera-derived feet positions and a planar homography approximate movement; speed is not measured by a physical sensor.
- Hit/path history grows with clip duration; the application is suitable for bounded clips, not an indefinitely running service.
- Lesson modules execute when run/imported; import reusable helpers from `utils/`, not the phase scripts.
- GPU execution, training, full 900-second analysis and interactive calibration were not validated in this submission pass.
