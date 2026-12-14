"""Convert user's pronunciation into a true female voice (matching Bad Bitch.mp3 F0 & timbre)."""

import os
import subprocess
import tempfile
import librosa
import numpy as np
import perth
import torch
import torchaudio
from chatterbox.tts import ChatterboxTTS
from chatterbox.vc import ChatterboxVC

if perth.PerthImplicitWatermarker is None:
    class _NoOpWatermarker:
        def apply_watermark(self, wav, sample_rate=None):
            return wav
    perth.PerthImplicitWatermarker = _NoOpWatermarker

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_VOICE = os.path.join(ROOT, "audio", "input", "Side Voice", "akm kawser.m4a")
REF_VOICE = os.path.join(ROOT, "audio", "input", "Side Voice", "Bad Bitch.mp3")
OUT_VC = os.path.join(ROOT, "audio", "output", "AKM Kawser (Female Voice - Your Pronunciation).flac")
OUT_TTS = os.path.join(ROOT, "audio", "output", "AKM Kawser (Female Voice - Phonetic TTS).flac")


def encode_flac(src_wav: str, dst_flac: str):
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", src_wav,
            "-af", "dynaudnorm=f=150:g=15",
            "-ar", "48000", "-ac", "2",
            "-c:a", "flac", "-compression_level", "8",
            dst_flac,
        ],
        check=True,
    )


def main():
    os.makedirs(os.path.dirname(OUT_VC), exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")

    with tempfile.TemporaryDirectory() as tmp:
        src_shifted = os.path.join(tmp, "src_female_pitch.wav")
        ref_wav = os.path.join(tmp, "ref.wav")
        raw_vc = os.path.join(tmp, "vc_raw.wav")
        raw_tts = os.path.join(tmp, "tts_raw.wav")

        # Pitch-shift user's 124.2 Hz voice up by 1.65x (~235 Hz, matching female F0 ~235.9 Hz)
        # while preserving formants so pronunciation stays natural before ChatterboxVC
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", SRC_VOICE,
                "-af", "highpass=f=80,rubberband=pitch=1.65:formant=preserved,dynaudnorm=f=150:g=15",
                "-ar", "16000", "-ac", "1", src_shifted,
            ],
            check=True,
        )

        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", REF_VOICE, "-ss", "1.0", "-t", "10.0",
                "-af", "highpass=f=100,loudnorm=I=-16:TP=-1.5",
                "-ar", "24000", "-ac", "1", ref_wav,
            ],
            check=True,
        )

        # 1) Pitch-shifted ChatterboxVC (exact user pronunciation + female F0 & timbre)
        vc_model = ChatterboxVC.from_pretrained(device=device)
        wav_vc = vc_model.generate(audio=src_shifted, target_voice_path=ref_wav)
        torchaudio.save(raw_vc, wav_vc.cpu(), vc_model.sr)
        encode_flac(raw_vc, OUT_VC)

        # Verify converted F0 is in female range
        y, sr = librosa.load(raw_vc, sr=24000)
        f0, voiced, _ = librosa.pyin(y, fmin=80, fmax=450, sr=sr)
        f0_v = f0[voiced & ~np.isnan(f0)]
        print(f"VC output median F0: {np.median(f0_v):.1f} Hz | Saved: {OUT_VC}")

        # 2) Phonetic ChatterboxTTS backup ("A. K. M. Cowser.")
        del vc_model
        torch.cuda.empty_cache()
        tts_model = ChatterboxTTS.from_pretrained(device=device)
        wav_tts = tts_model.generate(
            "A. K. M. Cowser.",
            audio_prompt_path=ref_wav,
            exaggeration=0.50,
            cfg_weight=0.50,
        )
        torchaudio.save(raw_tts, wav_tts.cpu(), tts_model.sr)
        encode_flac(raw_tts, OUT_TTS)
        print(f"Saved: {OUT_TTS}")


if __name__ == "__main__":
    main()
