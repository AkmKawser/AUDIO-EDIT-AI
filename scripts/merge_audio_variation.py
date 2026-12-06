"""Create the Slow(3x) -> Rock -> Slow -> Rock variation FLAC without altering the original merged version."""

import os
import subprocess
import tempfile
import numpy as np
from scipy.io import wavfile
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACOUSTIC_IN = os.path.join(ROOT, "audio", "input", "Wat U Want 2 (Acoustic).flac")
ROCK_IN = os.path.join(ROOT, "audio", "input", "Wat U Want 2.flac")
INST_IN = os.path.join(ROOT, "audio", "input", "Wat U Want 2 (Instrumental).flac")
VARIATION_OUT = os.path.join(ROOT, "audio", "output", "Wat U Want 2 (Merged - Rock-Slow-Rock).flac")
INST_OFFSET_SAMPLES = 4825  # Measured exact sample alignment: inst[i + 4825] == rock[i]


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
    os.makedirs(os.path.dirname(VARIATION_OUT), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ac_wav = os.path.join(tmp, "acoustic.wav")
        rk_wav = os.path.join(tmp, "rock.wav")
        inst_wav = os.path.join(tmp, "inst.wav")
        rk_intro_wav = os.path.join(tmp, "rock_intro_synced.wav")
        merged_wav = os.path.join(tmp, "variation.wav")

        run(["ffmpeg", "-y", "-i", ACOUSTIC_IN, "-ar", "48000", "-ac", "2", ac_wav])
        run(["ffmpeg", "-y", "-i", ROCK_IN, "-ar", "48000", "-ac", "2", rk_wav])
        run(["ffmpeg", "-y", "-i", INST_IN, "-ar", "48000", "-ac", "2", inst_wav])
        run([
            "ffmpeg", "-y", "-i", rk_wav, "-ss", "0.033", "-to", "14.087",
            "-af", "rubberband=tempo=0.99532578", "-ar", "48000", "-ac", "2", rk_intro_wav
        ])

        sr, ac = load_f64(ac_wav)
        _, rk_intro = load_f64(rk_intro_wav)
        _, rk_full = load_f64(rk_wav)
        _, inst_full = load_f64(inst_wav)

        # --- Part 1: 3x Acoustic Intro + Slow-to-Rock Transition (identical to base version) ---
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

        part1 = ac_bed.copy()
        part1[n_trans_start:n_trans_end] += np.column_stack([panned_L * gain, panned_R * gain])

        # --- Part 2: Rock -> Filtered Rock-Inst -> Pure Acoustic-Inst -> Acoustic Lyrics ---
        # At Bar 45 (RK 91.750s), swap vocal Rock to phase-locked Rock Instrumental for 4 bars (91.750s -> 98.810s)
        n_rk_drop = int(round(14.087 * sr))
        n_rk_r2s_start = int(round(91.750 * sr))
        n_rk_r2s_end = int(round(98.810 * sr))
        n_inst_bridge = n_rk_r2s_end - n_rk_r2s_start  # 4 bars (7.060s)
        n_overlap = n_inst_bridge // 2                 # 2 bars (3.530s) overlap Rock-Inst -> Acoustic-Inst

        rk_body = rk_full[n_rk_drop:n_rk_r2s_start].copy()
        inst_bridge = inst_full[
            n_rk_r2s_start + INST_OFFSET_SAMPLES : n_rk_r2s_end + INST_OFFSET_SAMPLES
        ].copy()

        # 5ms splice at start of rk_body
        n_sp = int(0.005 * sr)
        fade_s = np.linspace(0.0, 1.0, n_sp)[:, None]
        rk_body[:n_sp] = part1[-1:] * (1.0 - fade_s) + rk_body[:n_sp] * fade_s

        # 20ms phase-locked crossfade from vocal Rock into Rock Instrumental
        n_swap = int(0.020 * sr)
        t_swap = np.linspace(0.0, np.pi / 2.0, n_swap)[:, None]
        rk_tail_overlap = rk_full[n_rk_r2s_start : n_rk_r2s_start + n_swap].copy()
        inst_bridge[:n_swap] = rk_tail_overlap * np.cos(t_swap) + inst_bridge[:n_swap] * np.sin(t_swap)

        # Warm low-pass wash + cosine fade-out on the last 2 bars of Rock Instrumental
        b_lp, a_lp = signal.butter(2, 650.0 / (0.5 * sr), btype="low")
        inst_lp = signal.lfilter(b_lp, a_lp, inst_bridge[-n_overlap:], axis=0)
        w_lp = np.linspace(0.0, 1.0, n_overlap)[:, None] ** 1.4
        inst_bridge[-n_overlap:] = (1.0 - w_lp) * inst_bridge[-n_overlap:] + w_lp * inst_lp
        t_r2s = np.linspace(0.0, np.pi / 2.0, n_overlap)[:, None]
        inst_bridge[-n_overlap:] *= np.cos(t_r2s)

        rk_section = np.vstack([rk_body, inst_bridge])

        # Pure vocal-free Acoustic Guitar Instrumental (4 bars: AC 0.200s -> 7.260s)
        n_ac_inst_start = int(round(0.200 * sr))
        n_ac_inst_end = int(round(7.260 * sr))
        ac_inst = ac[n_ac_inst_start:n_ac_inst_end].copy()
        # Fade in over the first 2 bars (overlapping the filtered Rock Instrumental fade-out),
        # then play pure solo Acoustic Guitar for the next 2 bars!
        ac_inst[:n_overlap] *= np.sin(t_r2s)

        # Seamless 120ms pre-downbeat crossfade from Acoustic Instrumental (7.260s) into Acoustic Lyrics (98.970s -> end)
        n_ac_vox_start = int(round(98.970 * sr))
        n_xf_vox = int(round(0.120 * sr))
        pre_vox = ac[n_ac_vox_start - n_xf_vox : n_ac_vox_start].copy()
        theta_v = np.linspace(0.0, np.pi / 2.0, n_xf_vox)[:, None]
        ac_inst[-n_xf_vox:] = ac_inst[-n_xf_vox:] * np.cos(theta_v) + pre_vox * np.sin(theta_v)

        ac_lyrics_tail = ac[n_ac_vox_start:].copy()
        ac_slow_section = np.vstack([ac_inst, ac_lyrics_tail])

        # Assemble Part 1 + rk_section (overlapping last n_overlap with ac_slow_section)
        total_len = len(part1) + len(rk_section) - n_overlap + len(ac_slow_section)
        out = np.zeros((total_len, 2), dtype=np.float64)

        p = 0
        out[p : p + len(part1)] = part1
        p += len(part1)

        out[p : p + len(rk_section)] += rk_section
        p += len(rk_section) - n_overlap

        out[p : p + len(ac_slow_section)] += ac_slow_section

        peak = np.max(np.abs(out))
        if peak > 0.944:
            out *= 0.944 / peak
        print(f"Peak: {np.max(np.abs(out)):.4f} ({20*np.log10(np.max(np.abs(out))):.2f} dBFS) | Duration: {len(out)/sr:.2f}s")

        out_i16 = np.clip(np.round(out * 32767.0), -32768, 32767).astype(np.int16)
        wavfile.write(merged_wav, sr, out_i16)
        run(["ffmpeg", "-y", "-i", merged_wav, "-c:a", "flac", "-compression_level", "8", VARIATION_OUT])
        print(f"Saved: {VARIATION_OUT}")


if __name__ == "__main__":
    main()
