"""Merge Acoustic and Rock FLAC tracks with a seamless loop, beat-synced intro, and L-to-R panning."""

import os
import subprocess
import tempfile
import numpy as np
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACOUSTIC_IN = os.path.join(ROOT, "audio", "input", "Wat U Want 2 (Acoustic).flac")
ROCK_IN = os.path.join(ROOT, "audio", "input", "Wat U Want 2.flac")
MERGED_OUT = os.path.join(ROOT, "audio", "output", "Wat U Want 2 (Merged).flac")


def load_f64(path: str):
    sr, data = wavfile.read(path)
    if data.dtype == np.int16:
        data = data.astype(np.float64) / 32768.0
    elif data.dtype == np.int32:
        data = data.astype(np.float64) / 2147483648.0
    else:
        data = data.astype(np.float64)
    return sr, data


def run(cmd: list[str]):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    os.makedirs(os.path.dirname(MERGED_OUT), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ac_wav = os.path.join(tmp, "acoustic.wav")
        rk_wav = os.path.join(tmp, "rock.wav")
        rk_intro_wav = os.path.join(tmp, "rock_intro_synced.wav")
        merged_wav = os.path.join(tmp, "merged.wav")

        run(["ffmpeg", "-y", "-i", ACOUSTIC_IN, "-ar", "48000", "-ac", "2", ac_wav])
        run(["ffmpeg", "-y", "-i", ROCK_IN, "-ar", "48000", "-ac", "2", rk_wav])
        run([
            "ffmpeg", "-y", "-i", rk_wav, "-ss", "0.033", "-to", "14.087",
            "-af", "rubberband=tempo=0.99532578", "-ar", "48000", "-ac", "2", rk_intro_wav
        ])

        sr, ac = load_f64(ac_wav)
        _, rk_intro = load_f64(rk_intro_wav)
        _, rk_full = load_f64(rk_wav)

        n_ac_start_db = int(round(0.200 * sr))
        n_ac_loop_db = int(round(21.380 * sr))
        n_xfade = int(round(0.110 * sr))
        n_trans = int(round(14.120 * sr))

        loop1 = ac[:n_ac_loop_db].copy()
        n_fi = int(0.15 * sr)
        loop1[:n_fi] *= np.linspace(0.0, 1.0, n_fi)[:, None]

        pickup = ac[n_ac_start_db - n_xfade : n_ac_start_db].copy()
        theta_x = np.linspace(0.0, np.pi / 2.0, n_xfade)[:, None]
        loop1[-n_xfade:] = loop1[-n_xfade:] * np.cos(theta_x) + pickup * np.sin(theta_x)

        loop2 = ac[n_ac_start_db:n_ac_loop_db].copy()
        loop2[-n_xfade:] = loop2[-n_xfade:] * np.cos(theta_x) + pickup * np.sin(theta_x)

        loop3_and_cont = ac[n_ac_start_db : n_ac_loop_db + n_trans].copy()
        ac_bed = np.vstack([loop1, loop2, loop3_and_cont])

        n_trans_start = len(loop1) + len(loop2) + (n_ac_loop_db - n_ac_start_db)
        n_trans_end = len(ac_bed)

        n_ac_fade_start = n_trans_start + int(round(1.25 * sr))
        t_norm = np.linspace(0.0, 1.0, n_trans_end - n_ac_fade_start)
        ac_fade = (0.5 * (1.0 + np.cos(np.pi * t_norm))) ** 1.3
        ac_bed[n_ac_fade_start:] *= ac_fade[:, None]

        x_old = np.linspace(0, 1, len(rk_intro))
        x_new = np.linspace(0, 1, n_trans)
        rk_intro_exact = np.column_stack([
            np.interp(x_new, x_old, rk_intro[:, 0]),
            np.interp(x_new, x_old, rk_intro[:, 1]),
        ])

        rk_body = rk_full[int(round(14.087 * sr)):]
        out = np.zeros((n_trans_end + len(rk_body), 2), dtype=np.float64)
        out[:n_trans_end] = ac_bed

        u = np.linspace(0.0, 1.0, n_trans)
        pan = np.zeros(n_trans)
        mA, mB, mC = u <= 0.38, (u > 0.38) & (u <= 0.78), u > 0.78
        pan[mA] = -0.90
        pan[mB] = -0.90 + 1.80 * (0.5 * (1.0 - np.cos(np.pi * (u[mB] - 0.38) / 0.40)))
        pan[mC] = 0.90 * (0.5 * (1.0 + np.cos(np.pi * (u[mC] - 0.78) / 0.22)))

        gain = 0.35 + 0.65 * (u ** 0.85)
        n_rk_in = int(0.08 * sr)
        gain[:n_rk_in] *= np.linspace(0.0, 1.0, n_rk_in)

        rk_mono = 0.5 * (rk_intro_exact[:, 0] + rk_intro_exact[:, 1])
        theta = (pan + 1.0) * (np.pi / 4.0)
        stereo_mix = np.clip(1.0 - np.abs(pan) / 0.45, 0.0, 1.0)
        panned_L = (1.0 - stereo_mix) * (rk_mono * np.cos(theta) * np.sqrt(2.0)) + stereo_mix * rk_intro_exact[:, 0]
        panned_R = (1.0 - stereo_mix) * (rk_mono * np.sin(theta) * np.sqrt(2.0)) + stereo_mix * rk_intro_exact[:, 1]
        out[n_trans_start:n_trans_end] += np.column_stack([panned_L * gain, panned_R * gain])

        out[n_trans_end:] = rk_body
        n_splice = int(0.005 * sr)
        fade_s = np.linspace(0.0, 1.0, n_splice)[:, None]
        out[n_trans_end : n_trans_end + n_splice] = (
            out[n_trans_end - 1 : n_trans_end] * (1.0 - fade_s) + rk_body[:n_splice] * fade_s
        )

        peak = np.max(np.abs(out))
        if peak > 0.944:
            out *= 0.944 / peak

        out_i16 = np.clip(np.round(out * 32767.0), -32768, 32767).astype(np.int16)
        wavfile.write(merged_wav, sr, out_i16)
        run(["ffmpeg", "-y", "-i", merged_wav, "-c:a", "flac", "-compression_level", "8", MERGED_OUT])
        print(f"Saved: {MERGED_OUT}")


if __name__ == "__main__":
    main()
