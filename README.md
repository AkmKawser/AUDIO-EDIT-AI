# AUDIO-EDIT-AI

Local AI-assisted audio editing, beat-synced track mixing, voice cloning/conversion, stem separation, and karaoke/video production workspace running on Windows with NVIDIA CUDA (`NVIDIA GeForce RTX 2060`, 12 GB VRAM).

---

## Installed Tools, Environments & MCP Servers

### 1. MCP Servers (`C:\Users\USER\.gemini\config\mcp_config.json`)

| Server                    | Endpoint / Executable                                                             | Details                                                                                                                                                     |
| :------------------------ | :-------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`audacity`**    | `C:\Users\USER\.gemini\mcp-servers\audacity-mcp\.venv\Scripts\audacity-mcp.exe` | `audacity-mcp` v0.1.8 (`mod-script-pipe` bridge to `C:\Program Files\Audacity\Audacity.exe`)                                                          |
| **`voicestudio`** | `http://127.0.0.1:3900/mcp/` (`X-OmniVoice-Client-Id: google-antigravity`)    | VoiceStudio `v0.6.3` (`omnivoice` engine on `cuda`, 646 languages, voice cloning/design, speech TTS, transcription, dubbing prep, ACE Music v1 Flash) |

### 2. Local AI Voice, Separation & Synthesis Environmentts

| Component                        | Location                                                                                        | Installed Stack & Purpose                                                                                                                                                                                                                                                   |
| :------------------------------- | :---------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Applio (RVC v2)**        | `C:\Users\USER\.gemini\tools\Applio` (`.venv`, Python `3.11.18`)                          | `torch==2.11.0+cu128`, `torchaudio==2.11.0+cu128`, `hsvc==5.2.1`, `torchcrepe==0.0.24`, `torchfcpe==0.0.4`, `faiss-cpu==1.14.3`, `onnxruntime-gpu==1.22.0`, `gradio==6.20.0` — studio-grade Singing Voice Conversion & training (`app.py` / `core.py`) |
| **Voice Clone & Stem Env** | `C:\Users\USER\.gemini\voice-clone-venv` (Python `3.11.18`)                                 | `torch==2.6.0+cu124`, `torchaudio==2.6.0+cu124`, `chatterbox-tts==0.1.7` (TTS + VC), `demucs==4.1.0` (`htdemucs`), `pretty-midi==0.2.11.post0`, `mido==1.3.3`, `librosa==0.11.0`, `soundfile==0.14.0`, `scipy==1.17.1`, `numpy==1.26.4`               |
| **FluidSynth + SoundFont** | `C:\Users\USER\.gemini\tools\fluidsynth\fluidsynth-v2.6.4-win10-x64-cpp11\bin\fluidsynth.exe` | FluidSynth `v2.6.4` + `C:\Users\USER\.gemini\tools\soundfonts\MS_Basic.sf3` (`51 MB` Concert Grand Piano SoundFont)                                                                                                                                                   |

### 3. System Utilities

- **Python**: `3.14.7` (system global: `numpy`, `scipy`) + `3.11.18` (managed via `uv` `0.13.14`)
- **FFmpeg**: `9.1-full_build` (with `rubberband` time-stretching/pitch-shifting and `libmp3lame`)
- **Git**: `2.56.0.windows.2`
- **GPU**: `NVIDIA GeForce RTX 2060` (`12288 MiB`)

---

## Project Structure

```text
AUDIO-EDIT-AI/
├── README.md
├── Project-1/
│   ├── audio/
│   │   ├── input/
│   │   │   ├── Wat U Want 2.flac
│   │   │   ├── Wat U Want 2 (Acoustic).flac
│   │   │   ├── Wat U Want 2 (Instrumental).flac
│   │   │   └── Side Voice/
│   │   │       ├── Bad Bitch.mp3
│   │   │       ├── 01 POPTHATRUNK.flac
│   │   │       └── akm kawser.m4a
│   │   └── output/
│   │       ├── Wat U Want 2 (Merged).flac
│   │       ├── Wat U Want 2 (Merged - Rock-Slow-Rock).flac
│   │       ├── AKM Kawser (Female Voice - Your Pronunciation).flac
│   │       ├── AKM Kawser (Female Voice - Phonetic TTS).flac
│   │       └── AKM Kawser (POPTHATRUNK Clone - Phonetic TTS).flac
│   ├── scripts/
│   │   ├── merge_audio.py
│   │   ├── merge_audio_variation.py
│   │   ├── clone_voice.py
│   │   ├── convert_voice.py
│   │   └── clone_popthatrunk.py
│   └── chat/
│       └── chat.md
└── Project-2/
    ├── audio/
    │   ├── input/
    │   │   ├── Khayaal.flac
    │   │   ├── MITRAZ, Anmol A - Khayaal (Acoustic).mp3
    │   │   ├── Lyrics/Lyrics.txt
    │   │   └── Video Animation/
    │   └── output/
    │       ├── Khayaal (Acoustic Karaoke - Vocals Removed).flac
    │       ├── Khayaal (Karaoke - Cleaned Original).flac
    │       ├── MITRAZ, Anmol A - Khayaal (Acoustic).mp3
    │       ├── Khayaal animation 4K.mp4
    │       └── Khayaal animation 4K - Father and Son.mp4
    ├── docs/
    │   └── superpowers/specs/2026-12-15-khayaal-animation-design.md
    └── scripts/
        ├── generate_piano_karaoke.py
        ├── enhance_karaoke.py
        ├── replicate_karaoke.py
        └── khayaal_animation.py
```

---

## Quick Usage

- **Launch Applio (RVC v2 Web UI)**:
  ```powershell
  C:\Users\USER\.gemini\tools\Applio\.venv\Scripts\python.exe C:\Users\USER\.gemini\tools\Applio\app.py
  ```
- **Run Project-1 Audio Merge / Voice Cloning Scripts**:
  ```powershell
  python Project-1\scripts\merge_audio.py
  python Project-1\scripts\merge_audio_variation.py
  C:\Users\USER\.gemini\voice-clone-venv\Scripts\python.exe Project-1\scripts\convert_voice.py
  ```
- **Run Project-2 Karaoke / Animation Scripts**:
  ```powershell
  C:\Users\USER\.gemini\voice-clone-venv\Scripts\python.exe Project-2\scripts\generate_piano_karaoke.py
  ```
