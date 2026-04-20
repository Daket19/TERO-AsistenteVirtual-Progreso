import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import whisper

# ── parámetros comunes ────────────────────────────────────────────────────────
SAMPLE_RATE = 16000
SILENCE_THRESHOLD = 0.0005
SILENCE_DURATION = 1.5
CHUNK_DURATION = 0.1
MAX_RECORDING_SECS = 60
WAIT_TIMEOUT_SECS = 5

_model = None


def _get_model():
    global _model
    if _model is None:
        print("Cargando modelo Whisper...", flush=True)
        _model = whisper.load_model("base")
    return _model


def _transcribe(audio: np.ndarray) -> str:
    model = _get_model()
    result = model.transcribe(audio, fp16=False, language=None)
    return result["text"].strip()


# ── backend sounddevice (Linux nativo) ───────────────────────────────────────

def _listen_sounddevice() -> str:
    import sounddevice as sd

    chunk_samples = int(SAMPLE_RATE * CHUNK_DURATION)
    silence_chunks_needed = int(SILENCE_DURATION / CHUNK_DURATION)
    max_chunks = int(MAX_RECORDING_SECS / CHUNK_DURATION)
    wait_chunks = int(WAIT_TIMEOUT_SECS / CHUNK_DURATION)

    print("Escuchando... (habla ahora)", flush=True)

    frames = []
    silence_count = 0
    recording_started = False
    wait_count = 0

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32") as stream:
        while True:
            chunk, _ = stream.read(chunk_samples)
            chunk = chunk[:, 0]
            level = float(np.sqrt(np.mean(chunk ** 2)))

            if level > SILENCE_THRESHOLD:
                if not recording_started:
                    print("Grabando...", flush=True)
                recording_started = True
                silence_count = 0
                frames.append(chunk)
                if len(frames) >= max_chunks:
                    print("Límite máximo de grabación alcanzado.", flush=True)
                    break
            elif recording_started:
                frames.append(chunk)
                silence_count += 1
                if silence_count >= silence_chunks_needed:
                    break
            else:
                wait_count += 1
                if wait_count % 10 == 0:
                    remaining = WAIT_TIMEOUT_SECS - wait_count * CHUNK_DURATION
                    print(f"\rEsperando voz... ({remaining:.0f}s)", end="", flush=True)
                if wait_count >= wait_chunks:
                    print("\nNo se detectó voz.", flush=True)
                    return ""

    if not frames or len(frames) < int(0.3 / CHUNK_DURATION):
        return ""

    print("Procesando...", flush=True)
    return _transcribe(np.concatenate(frames))


# ── backend Windows Python (WSL2 → micrófono de Windows) ─────────────────────

def _listen_windows() -> str:
    """Graba audio usando Windows Python + sounddevice vía WSL interop."""
    project_root = Path(__file__).parent.parent

    # Convertir ruta Linux del script a ruta Windows
    win_script = subprocess.check_output(
        ["wslpath", "-w", str(project_root / "tools" / "record_win.py")],
        encoding="utf-8"
    ).strip()

    # Ruta Windows para el WAV temporal
    win_tmp = subprocess.check_output(
        ["powershell.exe", "-Command", "[System.IO.Path]::GetTempPath()"],
        encoding="cp1252", errors="ignore"
    ).strip()
    win_wav = win_tmp + "tero_rec.wav"
    linux_wav = subprocess.check_output(
        ["wslpath", win_wav], encoding="utf-8"
    ).strip()

    # Limpiar WAV anterior si quedó huérfano
    if os.path.exists(linux_wav):
        os.remove(linux_wav)

    # Ejecutar el script bajo Windows Python; stdout fluye directo al terminal
    proc = subprocess.run(
        ["python.exe", win_script, "--output", win_wav,
         "--threshold", str(SILENCE_THRESHOLD),
         "--silence",   str(SILENCE_DURATION),
         "--max",       str(MAX_RECORDING_SECS),
         "--wait",      str(WAIT_TIMEOUT_SECS)],
    )

    if proc.returncode != 0 or not os.path.exists(linux_wav):
        return ""

    try:
        return _transcribe(_load_wav_as_float(linux_wav))
    finally:
        try:
            os.remove(linux_wav)
        except OSError:
            pass


# ── utilidades WAV ────────────────────────────────────────────────────────────

def _load_wav_as_float(path: str) -> np.ndarray:
    """Lee un WAV mono int16 a 16 kHz y devuelve float32 normalizado."""
    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()

    dtype = np.int16 if sampwidth == 2 else np.int32
    audio = np.frombuffer(raw, dtype=dtype).astype(np.float32)
    if n_channels > 1:
        audio = audio.reshape(-1, n_channels).mean(axis=1)
    audio /= np.iinfo(dtype).max

    if sr != SAMPLE_RATE:
        audio = _resample(audio, sr, SAMPLE_RATE)
    return audio


def _resample(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    new_len = int(len(audio) * target_sr / orig_sr)
    indices = np.linspace(0, len(audio) - 1, new_len)
    return np.interp(indices, np.arange(len(audio)), audio).astype(np.float32)


# ── detección automática de backend ──────────────────────────────────────────

def _is_wsl() -> bool:
    try:
        with open("/proc/version") as f:
            return "microsoft" in f.read().lower()
    except OSError:
        return False


def listen() -> str:
    """Graba audio y retorna el texto transcripto.

    En WSL2 delega al script tools/record_win.py bajo Windows Python.
    En Linux nativo usa sounddevice directamente.
    """
    if _is_wsl():
        return _listen_windows()
    return _listen_sounddevice()


if __name__ == "__main__":
    text = listen()
    if text:
        print(f"Transcripción: {text}")
    else:
        print("No se capturó texto.")
        sys.exit(1)
