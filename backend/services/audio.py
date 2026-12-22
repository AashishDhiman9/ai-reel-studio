"""Free local narration and procedural audio helpers."""

import array
import math
import os
import random
import shutil
import subprocess
import threading
import wave
from pathlib import Path

from services.storage import project_directory


ROOT = Path(__file__).resolve().parents[2]
FRONTEND_PUBLIC = ROOT / "frontend" / "public" / "generated"
TTS_SCRIPT = Path(__file__).with_name("synthesize_windows.ps1")
PIPER_VOICE_PATH = ROOT / "assets" / "voices" / "hi_IN-rohan-medium.onnx"
SAMPLE_RATE = 22050
PIPER_VOICE = None
PIPER_VOICE_LOCK = threading.Lock()


def _voice_name(language: str) -> str | None:
    if os.name != "nt":
        return None
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return None
    # The PowerShell helper chooses an installed language voice, falling back to
    # the Windows default. Text and audio remain on this machine.
    return powershell


def available_voices() -> list[str]:
    """Return locally installed Windows speech voices without a network call."""
    if os.name != "nt":
        return ["Auto", "Piper Hindi (Rohan)"] if PIPER_VOICE_PATH.is_file() else ["Auto"]
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return ["Auto", "Piper Hindi (Rohan)"] if PIPER_VOICE_PATH.is_file() else ["Auto"]
    command = "Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; try { $s.GetInstalledVoices() | Where-Object {$_.Enabled} | ForEach-Object {$_.VoiceInfo.Name} } finally {$s.Dispose()}"
    try:
        result = subprocess.run([powershell, "-NoProfile", "-NonInteractive", "-Command", command],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ["Auto"]
    names = sorted({line.strip() for line in result.stdout.splitlines() if line.strip()}) if result.returncode == 0 else []
    piper_voice = ["Piper Hindi (Rohan)"] if PIPER_VOICE_PATH.is_file() else []
    return ["Auto", *names, *piper_voice]


def _load_piper_voice():
    global PIPER_VOICE
    if PIPER_VOICE is None:
        with PIPER_VOICE_LOCK:
            if PIPER_VOICE is None:
                from piper_tts import PiperVoice

                PIPER_VOICE = PiperVoice.load(str(PIPER_VOICE_PATH))
    return PIPER_VOICE


def synthesize_narration(text: str, output: Path, language: str, voice_preference: str = "Auto") -> tuple[bool, str]:
    use_piper = (
        language.casefold().startswith("hindi")
        and PIPER_VOICE_PATH.is_file()
        and voice_preference in {"Auto", "Piper Hindi (Rohan)"}
    )
    if use_piper:
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            voice = _load_piper_voice()
            with wave.open(str(output), "wb") as output_wave:
                voice.synthesize_wav(text, output_wave)
            if output.is_file() and output.stat().st_size >= 1000:
                return True, "Piper Hindi (Rohan)"
        except Exception as error:
            return False, f"Local Piper Hindi voice failed: {str(error)[:400]}"
    powershell = _voice_name(language)
    if not powershell:
        return False, "Windows local speech synthesis is unavailable on this platform."
    text_file = output.with_suffix(".txt")
    text_file.write_text(text, encoding="utf-8")
    try:
        result = subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(TTS_SCRIPT),
                "-TextPath",
                str(text_file),
                "-OutputPath",
                str(output),
                "-Language",
                language,
                "-VoiceName",
                voice_preference,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=150,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, str(error)
    finally:
        text_file.unlink(missing_ok=True)
    if result.returncode != 0 or not output.is_file() or output.stat().st_size < 1000:
        return False, (result.stderr or result.stdout or "Local speech synthesis failed.").strip()[-800:]
    voice = next((line.partition("=")[2] for line in result.stdout.splitlines() if line.startswith("VOICE=")), "Windows local voice")
    return True, voice


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as stream:
        return stream.getnframes() / max(stream.getframerate(), 1)


def _write_mono_wave(path: Path, samples: array.array, sample_rate: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(samples.tobytes())


def create_music(path: Path, duration_seconds: int, mood: str = "") -> None:
    """Create a quiet deterministic synth bed suited to the video mood."""
    sample_count = max(1, duration_seconds * SAMPLE_RATE)
    samples = array.array("h")
    if "horror" in mood.casefold():
        drone_notes = ((55.0, 55.7, 82.4), (49.0, 51.9, 73.4), (58.3, 59.0, 87.3), (46.2, 49.0, 69.3))
        for sample_index in range(sample_count):
            time_seconds = sample_index / SAMPLE_RATE
            chord = drone_notes[int(time_seconds // 6) % len(drone_notes)]
            fade = min(1.0, time_seconds / 1.5, max(0.0, (duration_seconds - time_seconds) / 1.8))
            slow_pulse = 0.66 + 0.34 * math.sin(2 * math.pi * 0.085 * time_seconds)
            drone = sum(math.sin(2 * math.pi * frequency * time_seconds) for frequency in chord) / len(chord)
            high_tension = math.sin(2 * math.pi * 164.8 * time_seconds) * (0.12 + 0.12 * math.sin(2 * math.pi * 0.04 * time_seconds))
            value = int(32767 * 0.18 * fade * slow_pulse * (0.72 * drone + high_tension))
            samples.append(max(-32768, min(32767, value)))
        _write_mono_wave(path, samples)
        return
    chord_progression = (
        (110.00, 164.81, 220.00),
        (98.00, 146.83, 196.00),
        (130.81, 196.00, 261.63),
        (110.00, 164.81, 220.00),
    )
    for sample_index in range(sample_count):
        time_seconds = sample_index / SAMPLE_RATE
        chord = chord_progression[int(time_seconds // 4) % len(chord_progression)]
        fade = min(1.0, time_seconds / 1.2, max(0.0, (duration_seconds - time_seconds) / 1.5))
        pad = sum(math.sin(2 * math.pi * frequency * time_seconds) for frequency in chord) / 3
        shimmer = math.sin(2 * math.pi * 440 * time_seconds) * 0.12
        kick_phase = time_seconds % 1.0
        kick = math.sin(2 * math.pi * (62 - 22 * kick_phase) * time_seconds) * math.exp(-kick_phase * 10) * 0.08
        value = int(32767 * 0.12 * fade * (0.78 * pad + shimmer + kick))
        samples.append(max(-32768, min(32767, value)))
    _write_mono_wave(path, samples)


def create_whoosh(path: Path) -> None:
    randomizer = random.Random(1818)
    count = int(SAMPLE_RATE * 0.62)
    samples = array.array("h")
    for index in range(count):
        position = index / count
        envelope = math.sin(math.pi * position) ** 1.4
        frequency = 500 + 1300 * position
        tonal = math.sin(2 * math.pi * frequency * index / SAMPLE_RATE) * 0.35
        noise = randomizer.uniform(-1, 1) * 0.24
        samples.append(int(32767 * envelope * (tonal + noise) * 0.35))
    _write_mono_wave(path, samples)


def prepare_project_audio(project_id: str, scenes: list[dict], language: str, duration: int,
                          voice_preference: str = "Auto", style: str = "") -> dict:
    public_dir = FRONTEND_PUBLIC / project_id
    project_audio_dir = project_directory(project_id) / "audio"
    public_dir.mkdir(parents=True, exist_ok=True)
    project_audio_dir.mkdir(parents=True, exist_ok=True)
    voices: list[str] = []
    narration_ready = 0

    for index, scene in enumerate(scenes):
        narration = str(scene.get("narration", "")).strip()
        if not narration:
            continue
        filename = f"scene-{index + 1:02d}.wav"
        public_audio = public_dir / filename
        succeeded, voice_or_error = synthesize_narration(narration, public_audio, language, voice_preference)
        if not succeeded:
            scene["audio_error"] = voice_or_error
            continue
        scene["audio_url"] = f"/generated/{project_id}/{filename}"
        scene["audio_duration_seconds"] = round(wav_duration(public_audio), 2)
        scene["audio_error"] = None
        shutil.copy2(public_audio, project_audio_dir / filename)
        narration_ready += 1
        if voice_or_error not in voices:
            voices.append(voice_or_error)

    music_path = public_dir / "music.wav"
    sfx_path = public_dir / "whoosh.wav"
    create_music(music_path, duration + 15, style)
    create_whoosh(sfx_path)
    shutil.copy2(music_path, project_audio_dir / "music.wav")
    shutil.copy2(sfx_path, project_audio_dir / "whoosh.wav")
    warnings = []
    if language.casefold().startswith("hindi") and voices and not any("(hi" in voice.casefold() for voice in voices):
        warnings.append("No Hindi system voice is installed; Windows used its available voice instead.")
    if narration_ready < len(scenes):
        warnings.append("One or more narration tracks could not be synthesized locally.")
    return {
        "narration_ready": narration_ready,
        "voice_names": voices,
        "warnings": warnings,
        "music_url": f"/generated/{project_id}/music.wav",
        "sfx_url": f"/generated/{project_id}/whoosh.wav",
    }
