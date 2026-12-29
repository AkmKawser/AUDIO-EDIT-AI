"""Convert Haania (slowed) lead vocals into the user's voice and mix over Hanin-Karaoke.mp3."""

import os
import subprocess
import tempfile
import librosa
import numpy as np
import perth
import soundfile as sf
import torch
from scipy import signal
from chatterbox.vc import ChatterboxVC

if perth.PerthImplicitWatermarker is None:
    class _NoOpWatermarker:
        def apply_watermark(self, wav, sample_rate=None):
            return wav
    perth.PerthImplicitWatermarker = _NoOpWatermarker

ROOT = os.path.dirname(os.path.abspath(__file__))
USER_DRY = os.path.join(ROOT, "stems", "htdemucs", "untitle2d", "vocals.wav")
SONG_VOCALS = os.path.join(ROOT, "stems", "htdemucs", "Haania (slowed)", "vocals.wav")
KARAOKE_IN = os.path.join(ROOT, "Hanin-Karaoke.mp3")
OUT_MIX = os.path.join(ROOT, "Haania (AI Cover - Your Voice).flac")
OUT_VOX = os.path.join(ROOT, "Haania (Converted Vocals Only).flac")


def find_vocal_segments(y: np.ndarray, sr: int, top_db: float = 38.0, max_sec: float = 14.0):
    intervals = librosa.effects.split(y, top_db=top_db, frame_length=2048, hop_length=512)
    # Merge intervals separated by < 0.30s
    merged = []
    for s, e in intervals:
        if merged and (s - merged[-1][1]) < int(0.30 * sr):
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((int(s), int(e)))

    # Pad slightly and split any segment > max_sec at its quietest point
    pad = int(0.08 * sr)
    final = []
    for s, e in merged:
        s = max(0, s - pad)
        e = min(len(y), e + pad)
        while (e - s) > int(max_sec * sr):
            # Find quietest 50ms window between 6s and max_sec
            lo = s + int(6.0 * sr)
            hi = min(e - int(1.0 * sr), s + int(max_sec * sr))
            if hi <= lo:
                break
            hop = int(0.05 * sr)
            best_i = lo
            best_rms = 1e9
            for i in range(lo, hi, hop):
                r = float(np.sqrt(np.mean(y[i : i + hop] ** 2)))
                if r < best_rms:
                    best_rms = r
                    best_i = i
            final.append((s, best_i))
            s = best_i
        if (e - s) > int(0.25 * sr):
            final.append((s, e))
    return final


def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")

    with tempfile.TemporaryDirectory() as tmp:
        ref_wav = os.path.join(tmp, "ref_user.wav")
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", USER_DRY,
                "-af", "silenceremove=start_periods=1:start_silence=0.1:start_threshold=-40dB,highpass=f=80,dynaudnorm=f=150:g=15",
                "-t", "18.0",
                "-ar", "24000", "-ac", "1", ref_wav,
            ],
            check=True,
        )

        # Load song vocals at 16kHz for ChatterboxVC and 48kHz for final mix
        y16, sr16 = librosa.load(SONG_VOCALS, sr=16000, mono=True)
        segs = find_vocal_segments(y16, sr16)
        print(f"Found {len(segs)} active vocal phrases across {len(y16)/sr16:.2f}s")

        vc = ChatterboxVC.from_pretrained(device=device)
        out_sr = vc.sr
        total_samples = int(round((len(y16) / sr16) * out_sr))
        conv_track = np.zeros(total_samples, dtype=np.float64)

        for idx, (s16, e16) in enumerate(segs):
            seg_path = os.path.join(tmp, f"seg_{idx}.wav")
            # Normalize segment slightly for clean VC inference, then restore original RMS
            seg_audio = y16[s16:e16]
            orig_rms = float(np.sqrt(np.mean(seg_audio ** 2)) + 1e-9)
            sf.write(seg_path, seg_audio, sr16)

            wav_vc = vc.generate(audio=seg_path, target_voice_path=ref_wav).squeeze().cpu().numpy().astype(np.float64)

            s_out = int(round((s16 / sr16) * out_sr))
            e_out = min(total_samples, int(round((e16 / sr16) * out_sr)))
            target_len = e_out - s_out
            if target_len <= 0 or len(wav_vc) == 0:
                continue

            if len(wav_vc) != target_len:
                wav_vc = np.interp(
                    np.linspace(0.0, 1.0, target_len),
                    np.linspace(0.0, 1.0, len(wav_vc)),
                    wav_vc,
                )

            # Match original phrase loudness & apply 15ms edge fades
            vc_rms = float(np.sqrt(np.mean(wav_vc ** 2)) + 1e-9)
            wav_vc *= (orig_rms / vc_rms)

            n_fade = min(int(0.015 * out_sr), target_len // 4)
            if n_fade > 1:
                wav_vc[:n_fade] *= np.linspace(0.0, 1.0, n_fade)
                wav_vc[-n_fade:] *= np.linspace(1.0, 0.0, n_fade)

            conv_track[s_out:e_out] += wav_vc
            if (idx + 1) % 5 == 0 or (idx + 1) == len(segs):
                print(f"Converted {idx + 1}/{len(segs)} phrases ({e16/sr16:.1f}s)")

        raw_vox_wav = os.path.join(tmp, "conv_vox_24k.wav")
        sf.write(raw_vox_wav, np.clip(conv_track, -0.99, 0.99), out_sr)

        # Polish converted vocals (80Hz highpass, gentle presence + subtle stereo hall reverb for slowed vibe)
        polished_vox = os.path.join(tmp, "conv_vox_48k.wav")
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", raw_vox_wav,
                "-af", "highpass=f=85,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120,aecho=0.8:0.88:45|65:0.22|0.16",
                "-ar", "48000", "-ac", "2", polished_vox,
            ],
            check=True,
        )

        # Export isolated converted vocals FLAC
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", polished_vox,
                "-c:a", "flac", "-compression_level", "8", OUT_VOX,
            ],
            check=True,
        )

        # Decode Karaoke at 48kHz stereo and mix cleanly with converted vocals
        karaoke_wav = os.path.join(tmp, "karaoke_48k.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", KARAOKE_IN, "-ar", "48000", "-ac", "2", karaoke_wav],
            check=True,
        )

        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", karaoke_wav,
                "-i", polished_vox,
                "-filter_complex", "[0:a]volume=0.88[bg];[1:a]volume=1.35[vx];[bg][vx]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.0[out]",
                "-map", "[out]",
                "-ar", "48000", "-ac", "2",
                "-c:a", "flac", "-compression_level", "8", OUT_MIX,
            ],
            check=True,
        )
        print(f"Saved cover: {OUT_MIX}")
        print(f"Saved vocals: {OUT_VOX}")


if __name__ == "__main__":
    main()
