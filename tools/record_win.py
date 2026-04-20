"""
Graba audio desde el micrófono de Windows y lo guarda como WAV.
Corre bajo Windows Python (python.exe), llamado desde WSL2.

Uso:
    python.exe record_win.py --output C:\\Temp\\out.wav [--threshold 0.04] [--silence 1.5] [--max 60] [--wait 10]
"""
import argparse
import sys
import wave

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000
CHUNK_DURATION = 0.1


def record(output_path: str, threshold: float, silence_secs: float,
           max_secs: float, wait_secs: float) -> int:
    chunk_samples = int(SAMPLE_RATE * CHUNK_DURATION)
    silence_chunks_needed = int(silence_secs / CHUNK_DURATION)
    max_chunks = int(max_secs / CHUNK_DURATION)
    wait_chunks = int(wait_secs / CHUNK_DURATION)
    min_frames = int(0.3 / CHUNK_DURATION)

    print("Escuchando... (habla ahora)", flush=True)

    frames = []
    silence_count = 0
    recording_started = False
    wait_count = 0

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16") as stream:
        while True:
            chunk, _ = stream.read(chunk_samples)
            mono = chunk[:, 0].astype(np.float32) / 32768.0
            level = float(np.sqrt(np.mean(mono ** 2)))

            if level > threshold:
                if not recording_started:
                    print("Grabando...", flush=True)
                recording_started = True
                silence_count = 0
                frames.append(chunk[:, 0].tobytes())
                if len(frames) >= max_chunks:
                    print("Límite máximo de grabación alcanzado.", flush=True)
                    break
            elif recording_started:
                frames.append(chunk[:, 0].tobytes())
                silence_count += 1
                if silence_count >= silence_chunks_needed:
                    break
            else:
                wait_count += 1
                if wait_count % 10 == 0:
                    remaining = wait_secs - wait_count * CHUNK_DURATION
                    print(f"\rEsperando voz... ({remaining:.0f}s)", end="", flush=True)
                if wait_count >= wait_chunks:
                    print("\nNo se detectó voz.", flush=True)
                    return 1

    if len(frames) < min_frames:
        print("Grabación demasiado corta (ruido).", flush=True)
        return 1

    with wave.open(output_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"".join(frames))

    print("Procesando...", flush=True)
    return 0


def diagnose():
    """Lista dispositivos de audio y mide nivel RMS del micrófono por defecto."""
    print("=== Dispositivos de audio disponibles ===\n")
    devices = sd.query_devices()
    default_input_idx = sd.default.device[0]

    for i, dev in enumerate(devices):
        if dev["max_input_channels"] == 0:
            continue
        marker = ">>> DEFECTO <<<" if i == default_input_idx else ""
        print(f"  [{i}] {dev['name']}")
        print(f"       canales entrada : {dev['max_input_channels']}")
        print(f"       sample rate     : {int(dev['default_samplerate'])} Hz")
        if marker:
            print(f"       {marker}")
        print()

    default = devices[default_input_idx]
    print(f"Micrófono activo: [{default_input_idx}] {default['name']}\n")

    # Mide nivel durante 3 s
    print("Midiendo nivel de entrada durante 3 segundos...")
    duration = 3.0
    chunk = int(SAMPLE_RATE * 0.1)
    levels = []
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16") as stream:
        samples_needed = int(duration / 0.1)
        for _ in range(samples_needed):
            data, _ = stream.read(chunk)
            rms = float(np.sqrt(np.mean((data.astype(np.float32) / 32768.0) ** 2)))
            levels.append(rms)
            bar = "#" * int(rms * 400)
            print(f"\r  RMS: {rms:.4f}  |{bar:<40}|", end="", flush=True)

    print(f"\n\nRMS promedio : {np.mean(levels):.4f}")
    print(f"RMS máximo   : {np.max(levels):.4f}")
    print(f"Threshold actual: {args.threshold}")
    if np.max(levels) < 0.04:
        print("\n[!] El nivel nunca supera el threshold — prueba hablar más fuerte")
        print("    o baja --threshold al correr record_win.py")
    else:
        print("\n[OK] El micrófono detecta señal por encima del threshold.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",    help="Ruta WAV de salida (Windows)")
    parser.add_argument("--threshold", type=float, default=0.0005)
    parser.add_argument("--silence",   type=float, default=1.5)
    parser.add_argument("--max",       type=float, default=60.0)
    parser.add_argument("--wait",      type=float, default=10.0)
    parser.add_argument("--diagnose",  action="store_true",
                        help="Lista dispositivos y mide nivel del micrófono")
    args = parser.parse_args()

    if args.diagnose:
        diagnose()
        sys.exit(0)

    if not args.output:
        parser.error("--output es obligatorio cuando no se usa --diagnose")

    sys.exit(record(args.output, args.threshold, args.silence, args.max, args.wait))
