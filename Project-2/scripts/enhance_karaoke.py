"""Make two better versions of the vocals-removed acoustic karaoke.

rich  : notes and timing are read from the recording and replayed on a sampled piano with
        soft strings and deep bass, so nothing of the separation noise is carried over.
clean : the recording itself, with the leftover vocal haze filtered out and a little space added.
"""

import os
import struct
import subprocess
import tempfile

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import median_filter
from scipy.signal import find_peaks, istft, stft

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "audio", "output")
SOURCE = os.path.join(OUT, "Khayaal (Acoustic Karaoke - Vocals Removed).flac")
FLUIDSYNTH = r"C:\Users\USER\.gemini\tools\fluidsynth\fluidsynth-v2.6.4-win10-x64-cpp11\bin\fluidsynth.exe"
SOUNDFONT = r"C:\Users\USER\.gemini\tools\soundfonts\MS_Basic.sf3"
SR = 48000


def load():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", SOURCE, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(float)


# ---------------------------------------------------------------- reading the notes
def onsets(mono):
    hop = 512
    _, _, z = stft(mono, SR, nperseg=4096, noverlap=4096 - hop)
    mag = np.log1p(100 * np.abs(z[:170]))                    # below 2 kHz, where the piano is clean
    flux = np.maximum(np.diff(mag, axis=1), 0).sum(0)
    peaks, _ = find_peaks(flux, distance=int(0.25 * SR / hop), prominence=flux.max() * 0.16)
    return [(p + 1) * hop / SR for p in peaks]


def spectrum(mono, a, b):
    seg = mono[max(int(a * SR), 0):max(int(b * SR), 1)]
    n = 1 << 16
    return np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n)) / max(len(seg), 1), SR / n


def notes_at(mono, t, nxt):
    """Pitches that are newly struck at time t, with their strength."""
    after, df = spectrum(mono, t + 0.02, min(t + 0.32, nxt))
    before, _ = spectrum(mono, t - 0.20, t - 0.02)
    new = np.maximum(after - 0.8 * before, 0)

    def level(m):
        f = 440 * 2 ** ((m - 69) / 12)
        return new[int(f * 0.981 / df):int(f * 1.019 / df) + 2].max()

    lv = {m: level(m) for m in range(38, 82)}
    top = max(lv.values())
    found = []
    for m in range(38, 82):
        if lv[m] < 0.16 * top or lv[m] < lv.get(m - 1, 0) or lv[m] < lv.get(m + 1, 0):
            continue
        # skip overtones of a lower note already found, unless clearly struck on their own
        if any(m - f in (12, 19, 24, 28, 31) and lv[m] < 0.7 * s for f, s in found):
            continue
        found.append((m, lv[m]))
    return found


# ---------------------------------------------------------------- writing MIDI
def midi(path, tracks):
    """tracks: (channel, program, volume, pan, [(start, end, pitch, velocity)], pedal_times)"""
    tpq = 1000                                               # 1 tick = 1 ms at 60 BPM

    def var(n):
        out = [n & 0x7F]
        while n > 0x7F:
            n >>= 7
            out.append((n & 0x7F) | 0x80)
        return bytes(reversed(out))

    chunks = []
    for ch, program, volume, pan, notes, pedal in tracks:
        ev = [(0, 0, bytes([0xC0 | ch, program])), (0, 0, bytes([0xB0 | ch, 7, volume])),
              (0, 0, bytes([0xB0 | ch, 10, pan])), (0, 0, bytes([0xB0 | ch, 91, 70]))]
        for t in pedal:
            ev += [(int(max(t - 0.03, 0) * tpq), 1, bytes([0xB0 | ch, 64, 0])),
                   (int((t + 0.03) * tpq), 2, bytes([0xB0 | ch, 64, 127]))]
        for a, b, p, v in notes:
            ev += [(int(a * tpq), 3, bytes([0x90 | ch, p, v])), (int(b * tpq), 0, bytes([0x80 | ch, p, 0]))]
        last, data = 0, b""
        for tick, _, msg in sorted(ev, key=lambda e: (e[0], e[1])):
            data += var(tick - last) + msg
            last = tick
        if ch == 0:
            data = b"\x00\xff\x51\x03" + (1000000).to_bytes(3, "big") + data
        chunks.append(b"MTrk" + struct.pack(">I", len(data) + 4) + data + b"\x00\xff\x2f\x00")
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), tpq) + b"".join(chunks))


def rich(x, tmp, total):
    mono = x.mean(1)
    times = onsets(mono)
    hits = []
    for i, t in enumerate(times):
        nxt = times[i + 1] if i + 1 < len(times) else total
        found = notes_at(mono, t, nxt)
        loud = np.sqrt(np.mean(mono[int(t * SR):int((t + 0.3) * SR)] ** 2))
        if found:
            hits.append((t, found, loud))
    groups = []                                              # the "da-dum" pairs share one pedal and chord
    for h in hits:
        if groups and h[0] - groups[-1][0][0] < 0.6:
            groups[-1].append(h)
        else:
            groups.append([h])

    ref = np.percentile([h[2] for h in hits], 90)
    piano, strings, bass, pedal = [], [], [], []
    for i, g in enumerate(groups):
        t0 = g[0][0]
        t1 = groups[i + 1][0][0] if i + 1 < len(groups) else total - 0.3
        pedal.append(t0)
        for t, found, loud in g:
            top = max(s for _, s in found)
            for m, s in found:
                vel = int(np.clip(40 + 38 * min(loud / ref, 1.15) + 14 * s / top, 35, 100))
                piano.append((t, t1 - 0.02, m, vel))
        pitches = sorted({m for _, found, _ in g for m, _ in found})
        low = pitches[0]
        while low > 45:
            low -= 12
        bass.append((t0, t1 - 0.05, low, 52))
        chord = sorted({55 + (m - 55) % 12 for m in pitches})           # close voicing around middle
        swell = 34 if t0 < 5.4 else 46                                  # quiet intro, fuller while singing
        strings += [(t0, t1 + 0.12, m, swell) for m in chord]

    path, wav = os.path.join(tmp, "rich.mid"), os.path.join(tmp, "rich.wav")
    midi(path, [(0, 0, 112, 64, piano, pedal), (1, 49, 62, 64, strings, []), (2, 32, 62, 64, bass, [])])
    subprocess.run([FLUIDSYNTH, "-ni", "-F", wav, "-r", str(SR), "-g", "0.7", "-R", "1", "-C", "1",
                    "-o", "synth.reverb.room-size=0.75", "-o", "synth.reverb.damp=0.35",
                    "-o", "synth.reverb.level=0.55", "-o", "synth.reverb.width=40",
                    SOUNDFONT, path], check=True, stdout=subprocess.DEVNULL)
    print(f"{len(hits)} hits, {len(groups)} chords, {len(piano)} piano notes")
    return wav


# ---------------------------------------------------------------- cleaning the recording
def clean(x, tmp):
    hop = 512
    out = np.zeros_like(x)
    for c in range(2):
        f, _, z = stft(x[:, c], SR, nperseg=4096, noverlap=4096 - hop)
        mag = np.abs(z)
        steady = median_filter(mag, (1, 41))                 # sustained tones
        burst = median_filter(mag, (41, 1))                  # clicks, breaths, consonant leftovers
        harm = steady ** 2 / (steady ** 2 + burst ** 2 + 1e-18)
        low = np.clip((1800 - f) / 800, 0, 1)[:, None]       # keep piano attacks untouched down low
        high = np.interp(f, [0, 4000, 7000, 10000, SR / 2], [1, 1, 0.3, 0.05, 0])[:, None]
        floor = np.percentile(mag, 20, axis=1)[:, None]
        gate = np.clip(1 - 1.5 * floor / (mag + 1e-12), 0.12, 1)
        z = z * (low + (1 - low) * harm) * gate * high
        y = istft(z, SR, nperseg=4096, noverlap=4096 - hop)[1]
        out[:len(y), c] = y[:len(x)]
    wav = os.path.join(tmp, "clean.wav")
    wavfile.write(wav, SR, out.astype(np.float32))
    return wav


def master(wav, name, extra, total, fade=1.6):
    path = os.path.join(OUT, name)
    chain = extra + "loudnorm=I=-15:TP=-1.0:LRA=9" + (f",afade=t=out:st={total - fade:.2f}:d={fade}" if fade else "") + ",apad"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af", chain, "-t", f"{total:.3f}",
                    "-ar", str(SR), "-ac", "2", "-c:a", "flac", path], check=True)
    print("saved", path)


if __name__ == "__main__":
    audio = load()
    seconds = len(audio) / SR
    with tempfile.TemporaryDirectory() as folder:
        master(rich(audio, folder, seconds), "Khayaal (Karaoke - Rich).flac",
               "highpass=f=35,equalizer=f=250:t=q:w=1:g=-1.5,equalizer=f=3000:t=q:w=1:g=1,", seconds)
        master(clean(audio, folder), "Khayaal (Karaoke - Cleaned Original).flac",
               "highpass=f=45,equalizer=f=180:t=q:w=1:g=2,equalizer=f=2500:t=q:w=1.2:g=1.5,"
               "aecho=0.8:0.75:47|89|137:0.22|0.16|0.11,extrastereo=m=1.4,", seconds)
