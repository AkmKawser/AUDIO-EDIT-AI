"""Generate a Piano Karaoke matching the exact 'da-dum... (breathe)' acoustic piano motif of Khayaal (Acoustic).mkv."""

import os
import subprocess
import tempfile
import librosa
import numpy as np
import pretty_midi
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FULL_IN = os.path.join(ROOT, "audio", "input", "Khayaal.flac")
OUT_FLAC = os.path.join(ROOT, "audio", "output", "Khayaal (Piano Karaoke).flac")

FLUIDSYNTH_EXE = r"C:\Users\USER\.gemini\tools\fluidsynth\fluidsynth-v2.6.4-win10-x64-cpp11\bin\fluidsynth.exe"
SOUNDFONT = r"C:\Users\USER\.gemini\tools\soundfonts\MS_Basic.sf3"

# Khayaal (Acoustic).mkv plays at ~87.2 BPM (1.37s per chord = 1.14x of Khayaal.flac's 1.20s)
# and in A Major / F# Minor (-1 semitone from Khayaal.flac's Bb Major).
TEMPO_SCALE = 1.14
TRANSPOSE_SEMITONES = -1

DIATONIC = {
    "Bb": (10, [10, 2, 5]),
    "Cm": (0,  [0, 3, 7]),
    "Dm": (2,  [2, 5, 9]),
    "Eb": (3,  [3, 7, 10]),
    "F":  (5,  [5, 9, 0]),
    "Gm": (7,  [7, 10, 2]),
}

# Open acoustic piano voicings matching Khayaal (Acoustic).mkv (D3+D4 -> A3+A4, E3+E4 -> B3+E4, F#3 -> C#4+E4+A4)
# Defined in Bb Major here and transposed by TRANSPOSE_SEMITONES (-1 -> A Major).
VOICINGS = {
    "Eb": ([39, 51], [58, 63, 67, 70]),  # -> D:  D2/D3  + A3-D4-F#4-A4
    "F":  ([41, 53], [60, 65, 69, 72]),  # -> E:  E2/E3  + B3-E4-G#4-B4
    "Gm": ([43, 55], [62, 67, 70, 74]),  # -> F#m: F#2/F#3+ C#4-F#4-A4-C#5
    "Bb": ([34, 46], [58, 62, 65, 70]),  # -> A:  A1/A2  + A3-C#4-E4-A4
    "Cm": ([36, 48], [60, 63, 67, 72]),  # -> Bm: B1/B2  + B3-D4-F#4-B4
    "Dm": ([38, 50], [57, 62, 65, 69]),  # -> C#m: C#2/C#3+ G#3-C#4-E4-G#4
}


def extract_song_map(wav_path: str):
    sr_raw, d = wavfile.read(wav_path)
    m = d.astype(np.float32).mean(axis=1) / 32768.0
    y = librosa.resample(m, orig_sr=sr_raw, target_sr=22050)
    sr = 22050

    y_harm, _ = librosa.effects.hpss(y)
    _, beats = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beats, sr=sr)
    chroma = librosa.feature.chroma_cqt(y=y_harm, sr=sr, hop_length=512)

    templates = {}
    for name, (_, tones) in DIATONIC.items():
        v = np.zeros(12)
        v[tones[0]] = 1.2
        v[tones[1]] = 0.85
        v[tones[2]] = 0.85
        templates[name] = v / np.linalg.norm(v)

    half_bars = []
    for b_idx in range(0, len(beat_times) - 1, 2):
        t0 = float(beat_times[b_idx]) * TEMPO_SCALE
        t1 = float(beat_times[min(b_idx + 2, len(beat_times) - 1)]) * TEMPO_SCALE
        f0 = librosa.time_to_frames(beat_times[b_idx], sr=sr, hop_length=512)
        f1 = librosa.time_to_frames(beat_times[min(b_idx + 2, len(beat_times) - 1)], sr=sr, hop_length=512)
        c_seg = chroma[:, f0 : max(f0 + 1, f1)].mean(axis=1)
        c_seg /= np.linalg.norm(c_seg) + 1e-9
        chord = max(templates.keys(), key=lambda k: np.dot(c_seg, templates[k]))
        bar_num = b_idx // 4 + 1
        half_bars.append((bar_num, t0, t1, chord))
    return half_bars


def add_note(piano, pitch: int, start: float, end: float, vel: int, rng):
    jitter = float(rng.uniform(-0.008, 0.008))
    s = max(0.0, start + jitter)
    e = max(s + 0.18, end + jitter)
    v = int(np.clip(vel + rng.integers(-4, 5), 25, 108))
    piano.notes.append(pretty_midi.Note(velocity=v, pitch=int(pitch + TRANSPOSE_SEMITONES), start=s, end=e))


def build_midi(half_bars, midi_path: str):
    rng = np.random.default_rng(42)
    pm = pretty_midi.PrettyMIDI(initial_tempo=87.2)
    piano = pretty_midi.Instrument(program=0, name="Acoustic Grand Piano")

    # Exact "da-dum... (breathe)" motif from Khayaal (Acoustic).mkv:
    # Hit 1 at t0 (bass root/octave), Hit 2 at t0 + ~0.34s (warm upper triad/fifth), then let ring!
    for idx, (bar_num, t0, t1, chord) in enumerate(half_bars):
        dur = max(0.5, t1 - t0)
        hit2 = t0 + min(0.35, 0.26 * dur)
        bass, rh = VOICINGS[chord]

        # Clean sustain pedal lift & press per chord
        piano.control_changes.append(pretty_midi.ControlChange(64, 0, max(0.0, t0 - 0.03)))
        piano.control_changes.append(pretty_midi.ControlChange(64, 127, t0 + 0.02))

        if bar_num <= 4 or (37 <= bar_num <= 40):
            # Intro & Bridge: exact Acoustic.mkv signature "da-dum... (breathe)"
            vel = 58
            add_note(piano, bass[1], t0, t1 - 0.05, vel, rng)
            add_note(piano, rh[1], t0 + 0.01, t1 - 0.05, vel - 6, rng)
            add_note(piano, rh[0], hit2, t1 - 0.05, vel + 2, rng)
            add_note(piano, rh[3], hit2 + 0.01, t1 - 0.05, vel, rng)
        elif bar_num <= 20 or (41 <= bar_num <= 48):
            # Verses & Pre-Chorus: same "da-dum... (breathe)" with slightly warmer bass + third
            vel = 68 if bar_num <= 11 else 74
            add_note(piano, bass[0], t0, t1 - 0.05, vel - 4, rng)
            add_note(piano, bass[1], t0 + 0.01, t1 - 0.05, vel, rng)
            add_note(piano, rh[0], hit2, t1 - 0.05, vel - 2, rng)
            add_note(piano, rh[1], hit2 + 0.01, t1 - 0.05, vel - 4, rng)
            add_note(piano, rh[2], hit2 + 0.02, t1 - 0.05, vel - 2, rng)
            # Gentle third-beat breath note on beat 2 in Pre-Chorus
            if bar_num >= 12:
                add_note(piano, rh[3], t0 + 0.62 * dur, t1 - 0.05, vel - 12, rng)
        else:
            # Choruses: fuller "da-dum" chordal swell + gentle beat-2 echo
            vel = 84
            add_note(piano, bass[0], t0, t1 - 0.04, vel, rng)
            add_note(piano, bass[1], t0 + 0.01, t1 - 0.04, vel - 2, rng)
            add_note(piano, rh[0], hit2, t1 - 0.04, vel - 2, rng)
            add_note(piano, rh[1], hit2 + 0.01, t1 - 0.04, vel - 4, rng)
            add_note(piano, rh[2], hit2 + 0.02, t1 - 0.04, vel - 2, rng)
            add_note(piano, rh[3], hit2 + 0.03, t1 - 0.04, vel - 6, rng)
            add_note(piano, rh[2], t0 + 0.62 * dur, t1 - 0.04, vel - 14, rng)

    # Final ring-out chord
    _, _, end_t, last_ch = half_bars[-1]
    bass, rh = VOICINGS[last_ch]
    piano.control_changes.append(pretty_midi.ControlChange(64, 127, end_t))
    add_note(piano, bass[0], end_t, end_t + 7.0, 56, rng)
    add_note(piano, bass[1], end_t + 0.02, end_t + 7.0, 54, rng)
    for k, p in enumerate(rh):
        add_note(piano, p, end_t + 0.34 + k * 0.04, end_t + 7.0, 54 - k * 3, rng)
    piano.control_changes.append(pretty_midi.ControlChange(64, 0, end_t + 7.5))

    pm.instruments.append(piano)
    pm.write(midi_path)
    return end_t + 7.5


def main():
    os.makedirs(os.path.dirname(OUT_FLAC), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        full_wav = os.path.join(tmp, "full.wav")
        midi_path = os.path.join(tmp, "khayaal_piano_acoustic.mid")
        raw_piano = os.path.join(tmp, "piano_raw.wav")

        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", FULL_IN, "-ar", "44100", "-ac", "2", full_wav],
            check=True,
        )
        half_bars = extract_song_map(full_wav)
        total_dur = build_midi(half_bars, midi_path)
        print(f"Built Acoustic-style MIDI ({len(half_bars)} half-bars, ~87.2 BPM, A Major, dur={total_dur:.1f}s)")

        subprocess.run(
            [
                FLUIDSYNTH_EXE, "-ni",
                "-F", raw_piano,
                "-r", "48000",
                "-g", "1.1",
                "-R", "1", "-C", "0",
                "-o", "synth.reverb.room-size=0.72",
                "-o", "synth.reverb.damp=0.40",
                "-o", "synth.reverb.level=0.60",
                SOUNDFONT, midi_path,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )

        fade_start = max(10.0, total_dur - 5.0)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", raw_piano,
                "-af", f"loudnorm=I=-14:TP=-1.0,afade=t=out:st={fade_start:.1f}:d=5",
                "-t", f"{total_dur:.1f}",
                "-ar", "48000", "-ac", "2",
                "-c:a", "flac", "-compression_level", "8",
                OUT_FLAC,
            ],
            check=True,
        )
        print(f"Saved: {OUT_FLAC}")


if __name__ == "__main__":
    main()
