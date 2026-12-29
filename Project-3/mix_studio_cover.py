"""Apply natural studio vocal polish (Spotify Pedalboard) and mix cleanly over Hanin-Karaoke.mp3."""

import os
import subprocess
import tempfile
import numpy as np
import soundfile as sf
from pedalboard import (
    Pedalboard,
    HighpassFilter,
    LowShelfFilter,
    PeakFilter,
    HighShelfFilter,
    Compressor,
    Reverb,
    Limiter,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW_RVC = os.path.join(ROOT, "Haania (RVCv3 Dry Vocals).wav")
KARAOKE_IN = os.path.join(ROOT, "Hanin-Karaoke.mp3")
OUT_VOX = os.path.join(ROOT, "Haania (Converted Vocals Only).flac")
OUT_MIX = os.path.join(ROOT, "Haania (AI Cover - Your Voice).flac")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # Read dry RVC vocal at 48kHz stereo
        vox_48 = os.path.join(tmp, "vox_48.wav")
        bg_48 = os.path.join(tmp, "bg_48.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", RAW_RVC, "-ar", "48000", "-ac", "2", vox_48],
            check=True,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", KARAOKE_IN, "-ar", "48000", "-ac", "2", bg_48],
            check=True,
        )

        vox, sr = sf.read(vox_48, dtype="float32")
        bg, _ = sf.read(bg_48, dtype="float32")

        # Studio vocal chain: crisp pronunciation presence (+1.8 dB @ 3.2 kHz), de-mud (-1.5 dB @ 320 Hz),
        # gentle air, smooth 2.2:1 compression, and natural hall reverb matching the slowed track
        board = Pedalboard([
            HighpassFilter(cutoff_frequency_hz=85.0),
            LowShelfFilter(cutoff_frequency_hz=200.0, gain_db=1.2),
            PeakFilter(cutoff_frequency_hz=320.0, gain_db=-1.5, q=1.2),
            PeakFilter(cutoff_frequency_hz=3200.0, gain_db=1.8, q=1.0),
            HighShelfFilter(cutoff_frequency_hz=9000.0, gain_db=0.8),
            Compressor(threshold_db=-18.0, ratio=2.2, attack_ms=14.0, release_ms=140.0),
            Reverb(room_size=0.56, damping=0.64, wet_level=0.16, dry_level=0.88, width=0.85),
            Limiter(threshold_db=-1.5),
        ])

        # Pedalboard expects (channels, samples)
        polished = board(vox.T, sr).T

        # Align exact length to karaoke
        n = min(len(bg), len(polished))
        polished_aligned = np.zeros_like(bg)
        polished_aligned[:n] = polished[:n]

        polished_wav = os.path.join(tmp, "vox_polished.wav")
        sf.write(polished_wav, np.clip(polished_aligned, -0.99, 0.99), sr, subtype="PCM_24")

        # Export isolated polished vocals FLAC
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", polished_wav, "-c:a", "flac", "-compression_level", "8", OUT_VOX],
            check=True,
        )

        # Mix cleanly over Hanin-Karaoke.mp3 with balanced vocal pocket & -14 LUFS master
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", bg_48,
                "-i", polished_wav,
                "-filter_complex", "[0:a]volume=0.86[bg];[1:a]volume=1.18[vx];[bg][vx]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.0[out]",
                "-map", "[out]",
                "-ar", "48000", "-ac", "2",
                "-c:a", "flac", "-compression_level", "8", OUT_MIX,
            ],
            check=True,
        )
        print(f"Saved studio mix: {OUT_MIX}")
        print(f"Saved polished vocals: {OUT_VOX}")


if __name__ == "__main__":
    main()
