import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

# A demo video: only the main-camera frames of a few chosen points (no replays, no cuts), with the original
# sound of those frames. 1920 x 1080, 25 fps, H.264 + AAC.
#
#   python tools/record_demo.py                    the step 7 broadcast view -> results/demo_broadcast.mp4
#   python tools/record_demo.py overlay            the step 8 full-screen overlay -> results/demo_overlay.mp4
#   python tools/record_demo.py overlay preview    play it in a window first (no sound, nothing saved)
#
# The whole video is still processed from the start (the names and stats need it); frames outside the
# chosen points are just not shown or saved.

import fractions
import runpy
import time

import av
import cv2
import numpy as np

VIDEO_PATH = rt.video_path()
# Which view, where it goes, and which points (first and last frame of each main-camera stretch).
DEMOS = {
    "broadcast": (
        "phase_4/07_broadcast_view.py",
        "results/demo_broadcast.mp4",
        [(883, 1776), (5904, 6608), (11734, 12206), (14668, 15274), (18665, 19215), (20657, 21364)],
    ),
    "overlay": (
        "phase_4/08_video_overlay.py",
        "results/demo_overlay.mp4",
        [(883, 1776), (3427, 3835)],
    ),  # the longest rally (22 shots) and a shorter one: 52 s
}
FPS, SAMPLE_RATE = 25, 44100
PER_FRAME = SAMPLE_RATE // FPS  # sound samples per video frame
PREVIEW_SIZE = (960, 540)  # preview window size (fits the screen with display scaling 150%)

preview = "preview" in sys.argv[1:]
SCRIPT, OUT_PATH, POINTS = DEMOS["overlay" if "overlay" in sys.argv[1:] else "broadcast"]
SCRIPT = rt.asset(SCRIPT)
OUT_PATH = str(rt.OUTPUT / Path(OUT_PATH).name)
rt.OUTPUT.mkdir(parents=True, exist_ok=True)
keep = set(f for a, b in POINTS for f in range(a, b))
last_needed = max(b for a, b in POINTS)
real_imshow, real_wait, real_resize = cv2.imshow, cv2.waitKey, cv2.resize

if not preview:
    # The original sound, stereo, so each kept frame can take its own slice.
    source = av.open(VIDEO_PATH)
    if not source.streams.audio:
        source.close()
        raise ValueError("Demo recording needs source audio; use run.py --headless for silent input")
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=SAMPLE_RATE)
    sound = np.concatenate(
        [out.to_ndarray() for frame in source.decode(source.streams.audio[0]) for out in resampler.resample(frame)],
        axis=1,
    )
    source.close()
    output = av.open(OUT_PATH, "w")
    video_stream = output.add_stream("libx264", rate=FPS)
    video_stream.width, video_stream.height, video_stream.pix_fmt = 1920, 1080, "yuv420p"
    video_stream.options = {"crf": "20", "preset": "medium"}
    audio_stream = output.add_stream("aac", rate=SAMPLE_RATE)
    audio_stream.layout = "stereo"
pending = np.zeros((2, 0), np.float32)  # sound waiting to fill a whole AAC frame
audio_pts = 0
written = 0
shown = 0
last_time = time.perf_counter()
start = time.time()


def write_audio(chunk):
    global pending, audio_pts
    pending = np.concatenate([pending, chunk], axis=1)
    size = audio_stream.codec_context.frame_size or 1024
    while pending.shape[1] >= size:
        frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(pending[:, :size]), format="fltp", layout="stereo")
        frame.sample_rate, frame.pts, frame.time_base = SAMPLE_RATE, audio_pts, fractions.Fraction(1, SAMPLE_RATE)
        audio_pts += size
        pending = pending[:, size:]
        for packet in audio_stream.encode(frame):
            output.mux(packet)


real_clock = time.perf_counter
recorder_time = 0.0  # seconds spent saving the demo; left out of the clock the script uses for its fps


def script_clock():
    # The script's fps should show how fast the analysis runs (as it would live), not how fast we save video.
    return real_clock() - recorder_time


def take_frame(name, picture):
    # Called by the script instead of cv2.imshow. The k-th picture is video frame k (shown in order).
    global shown, written, last_time, recorder_time
    began = real_clock()
    try:
        save_or_show(picture)
    finally:
        recorder_time += real_clock() - began


def save_or_show(picture):
    global shown, written, last_time
    k = shown
    shown += 1
    if k in keep:
        if preview:
            # Never faster than real time, so the preview plays at the video's speed.
            wait = 1 / FPS - (real_clock() - last_time)
            if wait > 0:
                time.sleep(wait)
            last_time = real_clock()
            real_imshow("Demo preview (press Q to quit)", real_resize(picture, PREVIEW_SIZE))
            if real_wait(1) & 0xFF == ord("q"):
                raise SystemExit("stopped")
        else:
            for packet in video_stream.encode(av.VideoFrame.from_ndarray(picture, format="bgr24")):
                output.mux(packet)
            write_audio(sound[:, k * PER_FRAME : (k + 1) * PER_FRAME])
        written += 1
    elif preview and k % 25 == 0:
        real_wait(1)  # keep the window responsive while skipping to the next point
    if k % 1000 == 0:
        print(f"frame {k} of {last_needed}   {time.time() - start:.0f} s   demo frames: {written}", flush=True)
    if k >= last_needed:
        raise SystemExit("done")


def keep_full_size(picture, size, *args, **kwargs):
    # The scripts shrink their picture to 960 x 540 for the window; the demo keeps the full 1920 x 1080.
    if tuple(size) == PREVIEW_SIZE:
        return picture
    return real_resize(picture, size, *args, **kwargs)


cv2.imshow, cv2.waitKey, cv2.resize = take_frame, (lambda delay: 0), keep_full_size
time.perf_counter = script_clock
try:
    try:
        runpy.run_path(SCRIPT, run_name="__main__")
    except SystemExit as error:
        if str(error) not in ("done", "stopped"):
            raise
finally:
    cv2.imshow, cv2.waitKey, cv2.resize = real_imshow, real_wait, real_resize
    time.perf_counter = real_clock
    if not preview:
        try:
            if pending.shape[1]:
                size = audio_stream.codec_context.frame_size or 1024
                write_audio(np.zeros((2, size - pending.shape[1]), np.float32))
            for packet in video_stream.encode():
                output.mux(packet)
            for packet in audio_stream.encode():
                output.mux(packet)
        finally:
            output.close()
    else:
        cv2.destroyAllWindows()
if not preview:
    print(f"saved {OUT_PATH}: {written} frames, {written / FPS:.0f} s")
else:
    print(f"preview finished: {written} frames, {written / FPS:.0f} s")
