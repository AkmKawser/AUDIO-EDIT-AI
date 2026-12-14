"""Recreate the piano of the vocals-removed karaoke, and nothing else.

Notes and timing are read from the recording, then each note's loudness is corrected by
rendering, listening back with the same measurement, and adjusting (a few rounds).
Finally the overall tone is matched to the recording.
"""

import os
import subprocess
import tempfile

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, istft, sosfiltfilt, stft

import enhance_karaoke as e


def level(mono, t, nxt, m):
    spec, df = e.spectrum(mono, t + 0.02, min(t + 0.32, nxt))
    f = 440 * 2 ** ((m - 69) / 12)
    return spec[int(f * 0.981 / df):int(f * 1.019 / df) + 2].max() + 1e-9


def render(notes, pedal, folder):
    path, wav = os.path.join(folder, "p.mid"), os.path.join(folder, "p.wav")
    e.midi(path, [(0, 0, 112, 64, [(a, b, m, int(round(v))) for a, b, m, v in notes], pedal)])
    subprocess.run([e.FLUIDSYNTH, "-ni", "-F", wav, "-r", str(e.SR), "-g", "0.6", "-R", "1", "-C", "0",
                    "-o", "synth.reverb.room-size=0.55", "-o", "synth.reverb.damp=0.45",
                    "-o", "synth.reverb.level=0.35", e.SOUNDFONT, path], check=True, stdout=subprocess.DEVNULL)
    sr, data = wavfile.read(wav)
    data = data.astype(float)
    return data / (32768.0 if data.max() > 2 else 1.0)


def match_tone(y, target):
    """Gentle EQ so the replica's average spectrum follows the recording's (up to 5 kHz)."""
    def average(x):
        f, _, z = stft(x, e.SR, nperseg=4096, noverlap=3072)
        return f, np.sqrt((np.abs(z) ** 2).mean(1))

    f, want = average(target)
    _, have = average(y.mean(1))
    edges = 50 * 2 ** (np.arange(0, 22) / 3)
    centres, gains = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        band = (f >= lo) & (f < hi)
        if band.any() and hi < 5200:
            centres.append(np.sqrt(lo * hi))
            gains.append(20 * np.log10((want[band].mean() + 1e-12) / (have[band].mean() + 1e-12)))
    gains = np.array(gains) - np.median(gains)
    gains = np.clip(np.convolve(np.pad(gains, 1, mode="edge"), [0.25, 0.5, 0.25], "valid"), -8, 8)
    curve = 10 ** (np.interp(f, centres, gains) / 20)
    out = np.zeros_like(y)
    for c in range(2):
        _, _, z = stft(y[:, c], e.SR, nperseg=4096, noverlap=3072)
        back = istft(z * curve[:, None], e.SR, nperseg=4096, noverlap=3072)[1]
        out[:len(back), c] = back[:len(y)]
    return out


def follow_dynamics(y, target):
    """Make the replica swell and fade like the recording (measured below 2 kHz, away from the noise)."""
    low = butter(6, 2000, fs=e.SR, output="sos")

    def envelope(x):
        return np.sqrt(np.maximum(uniform_filter1d(sosfiltfilt(low, x) ** 2, int(0.06 * e.SR)), 0)) + 1e-4

    gain = envelope(target) / envelope(y.mean(1))
    gain /= np.median(gain)
    gain = uniform_filter1d(np.clip(gain, 0.08, 4.0), int(0.02 * e.SR))
    return y * gain[:, None]


def main():
    mono = e.load().mean(1)
    total = len(mono) / e.SR
    times = e.onsets(mono)
    hits = []                                                   # (time, next time, pitches)
    for i, t in enumerate(times):
        nxt = times[i + 1] if i + 1 < len(times) else total
        hits.append((t, nxt, [m for m, _ in e.notes_at(mono, t, nxt)]))
    starts = [h[0] for i, h in enumerate(hits) if i == 0 or h[0] - hits[i - 1][0] >= 0.6]
    ends = starts[1:] + [total - 0.3]

    notes, key = [], []
    for t, nxt, pitches in hits:
        stop = next(b for a, b in zip(starts, ends) if a <= t < b or b == total - 0.3)
        for m in pitches:
            notes.append([t, stop - 0.02, m, 64.0])
            key.append((t, nxt, m))

    with tempfile.TemporaryDirectory() as folder:
        want = np.array([20 * np.log10(level(mono, *k)) for k in key])
        for round_ in range(5):
            y = render(notes, starts, folder)
            have = np.array([20 * np.log10(level(y.mean(1), *k)) for k in key])
            diff = want - have
            diff -= np.median(diff)                              # overall volume is set at the end
            print(f"round {round_}: typical note error {np.median(np.abs(diff)):.1f} dB")
            for note, d in zip(notes, diff):
                note[3] = float(np.clip(note[3] * 10 ** (0.6 * d / 40), 18, 120))
        y = render(notes, starts, folder)[:len(mono)]
        y = np.pad(y, ((0, len(mono) - len(y)), (0, 0)))
        y = follow_dynamics(match_tone(y, mono), mono)
        y *= 0.7 / np.abs(y).max()
        wav = os.path.join(folder, "out.wav")
        wavfile.write(wav, e.SR, y.astype(np.float32))
        e.master(wav, "Khayaal (Karaoke - Piano Replica).flac", "highpass=f=35,", total, fade=0)


if __name__ == "__main__":
    main()
