"""Clone the female voice from Bad Bitch.mp3 using Chatterbox TTS on CUDA."""

import os
import subprocess
import tempfile
import perth
import torch
import torchaudio
from chatterbox.tts import ChatterboxTTS

if perth.PerthImplicitWatermarker is None:
    class _NoOpWatermarker:
        def apply_watermark(self, wav, sample_rate=None):
            return wav
    perth.PerthImplicitWatermarker = _NoOpWatermarker

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_AUDIO = os.path.join(ROOT, "audio", "input", "Side Voice", "Bad Bitch.mp3")
OUT_DIR = os.path.join(ROOT, "audio", "output")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")

    with tempfile.TemporaryDirectory() as tmp:
        ref_wav = os.path.join(tmp, "ref_voice.wav")
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", REF_AUDIO, "-ss", "1.0", "-t", "10.0",
                "-af", "highpass=f=100,loudnorm=I=-16:TP=-1.5",
                "-ar", "24000", "-ac", "1", ref_wav,
            ],
            check=True,
        )

        model = ChatterboxTTS.from_pretrained(device=device)
        text = "A. K. M. Kawser, Y. T."

        takes = [
            ("AKM Kawser YT (Voice Clone).flac", 0.45, 0.50),
            ("AKM Kawser YT (Voice Clone - Expressive).flac", 0.70, 0.40),
        ]

        for filename, exag, cfg in takes:
            wav = model.generate(
                text,
                audio_prompt_path=ref_wav,
                exaggeration=exag,
                cfg_weight=cfg,
            )
            tmp_out = os.path.join(tmp, filename + ".wav")
            torchaudio.save(tmp_out, wav.cpu(), model.sr)

            final_path = os.path.join(OUT_DIR, filename)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-i", tmp_out,
                    "-af", "loudnorm=I=-14:TP=-1.0",
                    "-ar", "48000", "-ac", "2",
                    "-c:a", "flac", "-compression_level", "8",
                    final_path,
                ],
                check=True,
            )
            print(f"Saved: {final_path}")


if __name__ == "__main__":
    main()
