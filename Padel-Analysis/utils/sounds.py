import atexit

import av
import numpy as np
from scipy.signal import butter, find_peaks, sosfilt, stft

SAMPLE_RATE = 44100  # the sound is read at full quality: the crack of a racket goes up to 16 kHz
BAND = (1000, 8000)  # Hz: a hit is a sudden jump in loudness here; voices and crowd are mostly lower
STEP = 0.005  # seconds between two loudness measurements (a click lasts only a few milliseconds)
WINDOW = 512  # sound samples per measurement (12 ms)
MIN_STRENGTH = 2  # how sudden a click must be to count (sum of the jumps in loudness over the band)
MIN_GAP = 0.2  # seconds between two clicks
CHUNK = 0.2  # seconds: new sound is checked for clicks in pieces of this length
CONTEXT = 0.3  # seconds of older sound kept in front of each piece (to see what came just before a click)
AFTER = 0.25  # seconds of sound waited for after a click before judging it (to see how fast it fades)
KEEP = 1.0  # seconds of sound kept in memory

# What a racket sounds like, measured on the very high pitches (above 6 kHz), 1 ms at a time:
#   rise  = how much louder the click is than just before it (dB)
#   drop  = how much quieter it is again 15-60 ms later (dB)
#   width = how long it stays near its loudest (ms)
# A racket is a crack: a big rise, gone within a few ms. Glass rattles on (no drop), a bounce is soft.
HIGH_PITCH = 6000
SURE = {"rise": 25, "drop": 15, "width": 5}  # sounds like a racket for sure
MAYBE = {"rise": 12, "drop": 12, "width": 9}  # could be a soft or far racket hit
HIGH_PASS = butter(4, HIGH_PITCH, "highpass", fs=SAMPLE_RATE, output="sos")


def click_times(sound):
    # The moments (seconds from the start of "sound") of every sudden click, with how strong it is.
    hop = int(SAMPLE_RATE * STEP)
    freqs, times, spectrum = stft(sound, SAMPLE_RATE, nperseg=WINDOW, noverlap=WINDOW - hop)
    band = (freqs > BAND[0]) & (freqs < BAND[1])
    loudness = np.log1p(np.abs(spectrum[band]) * 100)
    # How much louder each moment is than the one before, added up over the band. A click is a big jump.
    jump = np.maximum(0, np.diff(loudness, axis=1)).sum(axis=0)
    peaks, info = find_peaks(jump, height=MIN_STRENGTH, distance=int(MIN_GAP / STEP))
    return times[peaks + 1], info["peak_heights"]


def high_pitch_db(sound):
    # Loudness of the very high pitches, in dB, averaged over 1 ms, for every sample.
    high = sosfilt(HIGH_PASS, sound)
    ms = SAMPLE_RATE // 1000
    return 10 * np.log10(np.convolve(high**2, np.ones(ms) / ms, "same") + 1e-12)


def racket_sound(high_db, time):
    # "sure", "maybe" or "no": does the click at this time (seconds from the start of high_db) sound like a racket?
    ms = SAMPLE_RATE // 1000
    centre = int(time * SAMPLE_RATE)
    start = max(centre - 60 * ms, 40 * ms)
    end = min(centre + 60 * ms, len(high_db) - 60 * ms)
    if end <= start:
        return "no"
    loudest = start + int(np.argmax(high_db[start:end]))
    peak = high_db[loudest]
    rise = peak - np.median(high_db[loudest - 40 * ms : loudest - 5 * ms])
    drop = peak - np.median(high_db[loudest + 15 * ms : loudest + 60 * ms])
    width = np.sum(high_db[loudest - 5 * ms : loudest + 15 * ms] > peak - 10) / ms
    for kind, limits in (("sure", SURE), ("maybe", MAYBE)):
        if rise >= limits["rise"] and drop >= limits["drop"] and width <= limits["width"]:
            return kind
    return "no"


class SoundListener:
    # Listens to the video's sound as it plays, like it would on a live stream: it only ever reads the
    # sound up to the moment of the newest video frame, and finds the clicks in it piece by piece.
    # Times are counted in sound samples, and every piece starts on the same grid of STEP measurements,
    # so a click gets exactly the same time whichever piece it is found in.

    def __init__(self, video_path, fps):
        self.fps = fps
        self.container = av.open(video_path)
        self.available = bool(self.container.streams.audio)
        self.packets = self.container.decode(self.container.streams.audio[0]) if self.available else iter(())
        atexit.register(self.close)
        self.resampler = av.AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
        self.hop = int(SAMPLE_RATE * STEP)  # samples between two loudness measurements
        self.sound = np.zeros(0, np.float32)  # the last KEEP seconds (or more) of sound
        self.first = 0  # sample number of self.sound[0], since the start of the video
        self.checked = 0  # clicks before this sample have been found already
        self.last_click = -SAMPLE_RATE
        self.clicks = {}  # video frame number -> "sure" | "maybe" | "no" (does it sound like a racket?)
        self.finished = False

    def close(self):
        self.container.close()

    def on_grid(self, sample):
        return sample // self.hop * self.hop

    def listen(self, frame_number):
        # Read the sound up to this video frame, and look for clicks in the new part.
        until = int((frame_number + 1) / self.fps * SAMPLE_RATE)
        while self.first + len(self.sound) < until and not self.finished:
            try:
                frame = next(self.packets)
            except StopIteration:
                self.finished = True
                break
            new = [out.to_ndarray().reshape(-1) for out in self.resampler.resample(frame)]
            self.sound = np.concatenate([self.sound] + new)
        ready = self.first + len(self.sound) - int(AFTER * SAMPLE_RATE)  # clicks up to here can be judged
        if ready - self.checked >= CHUNK * SAMPLE_RATE or (self.finished and ready > self.checked):
            self.check(self.on_grid(ready))

    def check(self, last):
        # Find the clicks between self.checked and last, with CONTEXT seconds of sound in front.
        piece_start = max(self.first, self.on_grid(self.checked - int(CONTEXT * SAMPLE_RATE)))
        piece = self.sound[piece_start - self.first :]
        high_db = high_pitch_db(piece)
        for time, strength in zip(*click_times(piece)):
            moment = piece_start + int(round(time * SAMPLE_RATE))
            if (
                moment < self.checked
                or moment >= last
                or moment - self.last_click < MIN_GAP * SAMPLE_RATE - self.hop / 2
            ):
                continue
            self.last_click = moment
            frame = int(round(moment / SAMPLE_RATE * self.fps))
            kind = racket_sound(high_db, time)
            if frame not in self.clicks or kind == "sure" or (kind == "maybe" and self.clicks[frame] == "no"):
                self.clicks[frame] = kind
        self.checked = last
        # Forget old sound (a whole number of measurements, so the grid stays the same).
        cut = max(0, self.on_grid(len(self.sound) - int(KEEP * SAMPLE_RATE)))
        self.sound = self.sound[cut:]
        self.first += cut
