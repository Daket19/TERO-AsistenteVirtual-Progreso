"""
Síntesis de voz: edge-tts (voz natural) + reproducción Windows nativa vía PowerShell.
No depende de pygame ni del subsistema de audio de WSL2.

Flujo por chunk:
  1. edge-tts genera un MP3 en el TEMP de Windows (accesible desde WSL2 vía /mnt/c/...)
  2. PowerShell -Sta reproduce el MP3 con System.Windows.Media.MediaPlayer
  3. Si MediaPlayer falla, SAPI5 habla el chunk directamente (sin archivos)
"""

import asyncio
import os
import re
import subprocess
import sys
import uuid

import edge_tts

VOICE = "es-ES-AlvaroNeural"
_MAX_CHARS = 150

# ── Windows TEMP accesible desde WSL2 (se detecta una sola vez) ──────────────

_win_temp_wsl: str | None = None
_win_temp_checked: bool = False


def _get_win_temp() -> str | None:
    """
    Retorna el directorio TEMP de Windows como ruta WSL-accesible, o None si falla.
    El resultado se cachea en la primera llamada para no relanzar PowerShell.
    """
    global _win_temp_wsl, _win_temp_checked
    if _win_temp_checked:
        return _win_temp_wsl
    _win_temp_checked = True
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "$env:TEMP"],
            capture_output=True, text=True, errors="ignore", timeout=5,
        )
        win_path = r.stdout.strip()
        if win_path:
            r2 = subprocess.run(
                ["wslpath", win_path],
                capture_output=True, text=True, errors="ignore", timeout=5,
            )
            wsl_path = r2.stdout.strip()
            if wsl_path and os.path.isdir(wsl_path):
                _win_temp_wsl = wsl_path
    except Exception:
        pass
    return _win_temp_wsl


def _to_win_path(wsl_path: str) -> str | None:
    """Convierte ruta WSL a ruta Windows con backslashes. Retorna None si falla."""
    try:
        r = subprocess.run(
            ["wslpath", "-w", wsl_path],
            capture_output=True, text=True, errors="ignore", timeout=5,
        )
        return r.stdout.strip() or None
    except Exception:
        return None


# ── división de texto ─────────────────────────────────────────────────────────

def _split_text(text: str, max_chars: int = _MAX_CHARS) -> list[str]:
    """Divide en chunks por límites de oración sin superar max_chars."""
    raw = re.split(r"(?<=[.!?;:])\s+", text.strip())
    sentences = [s.strip() for s in raw if s.strip()]
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_force_split(sentence, max_chars))
        elif current and len(current) + 1 + len(sentence) > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = (current + " " + sentence).strip() if current else sentence
    if current:
        chunks.append(current)
    return chunks


def _force_split(text: str, max_chars: int) -> list[str]:
    """Corta en comas o espacios; nunca a mitad de palabra."""
    parts: list[str] = []
    while len(text) > max_chars:
        idx = text.rfind(",", 0, max_chars)
        if idx == -1:
            idx = text.rfind(" ", 0, max_chars)
        if idx == -1:
            idx = max_chars
        parts.append(text[: idx + 1].strip())
        text = text[idx + 1 :].strip()
    if text:
        parts.append(text)
    return parts


# ── síntesis con edge-tts ────────────────────────────────────────────────────

async def _synthesize(text: str, path: str) -> None:
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(path)


# ── reproducción: Windows MediaPlayer vía PowerShell -Sta ────────────────────

# -Sta es obligatorio: System.Windows.Media.MediaPlayer requiere un STA thread.
# El script sondea NaturalDuration hasta que el archivo está cargado (máx. 5 s),
# luego duerme exactamente lo que dura el audio + 400 ms de margen.
_PS_PLAY = """\
Add-Type -AssemblyName presentationCore
$mp = [System.Windows.Media.MediaPlayer]::new()
$mp.Open([System.Uri]::new('file:///{uri_path}'))
$waited = 0
while (-not $mp.NaturalDuration.HasTimeSpan -and $waited -lt 50) {{
    Start-Sleep -Milliseconds 100
    $waited++
}}
$mp.Play()
if ($mp.NaturalDuration.HasTimeSpan) {{
    Start-Sleep -Milliseconds ([int]$mp.NaturalDuration.TimeSpan.TotalMilliseconds + 400)
}} else {{
    Start-Sleep -Seconds 8
}}
$mp.Close()
"""


def _play_mediaplayer(win_path: str) -> bool:
    """Reproduce un MP3 con MediaPlayer. Retorna True si el proceso salió sin error."""
    uri_path = win_path.replace("\\", "/")
    script = _PS_PLAY.format(uri_path=uri_path)
    try:
        r = subprocess.run(
            ["powershell.exe", "-Sta", "-NoProfile", "-NonInteractive", "-Command", script],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=60,
        )
        return r.returncode == 0
    except Exception:
        return False


# ── fallback: SAPI5 nativo (sin archivos, sin edge-tts) ──────────────────────

def _speak_sapi(text: str) -> None:
    """Habla el texto directamente con el motor SAPI5 de Windows. Bloquea hasta terminar."""
    escaped = text.replace("'", "''")
    script = (
        "$s = New-Object -ComObject SAPI.SpVoice; "
        "$s.Rate = 0; $s.Volume = 100; "
        f"[void]$s.Speak('{escaped}')"
    )
    try:
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
    except Exception:
        pass


# ── función pública ───────────────────────────────────────────────────────────

def speak(text: str) -> None:
    """
    Convierte texto a voz y lo reproduce en Windows sin usar pygame.

    Por cada chunk (≤ 150 caracteres):
      1. edge-tts sintetiza el MP3 en Windows TEMP
      2. PowerShell MediaPlayer lo reproduce de forma síncrona
      3. Si falla (returncode != 0 o excepción), SAPI5 habla el chunk directamente
    """
    if not text or not text.strip():
        return

    chunks = _split_text(text)
    if not chunks:
        return

    win_temp = _get_win_temp()
    loop = asyncio.new_event_loop()
    try:
        for chunk in chunks:
            spoken = False

            # ── intento 1: edge-tts → MP3 → MediaPlayer ──────────────────────
            if win_temp:
                tmp_wsl = os.path.join(win_temp, f"tero_{uuid.uuid4().hex[:8]}.mp3")
                try:
                    loop.run_until_complete(_synthesize(chunk, tmp_wsl))
                    win_path = _to_win_path(tmp_wsl)
                    if win_path:
                        spoken = _play_mediaplayer(win_path)
                except Exception:
                    pass
                finally:
                    try:
                        if os.path.exists(tmp_wsl):
                            os.remove(tmp_wsl)
                    except Exception:
                        pass

            # ── intento 2: SAPI5 directo ──────────────────────────────────────
            if not spoken:
                _speak_sapi(chunk)
    finally:
        loop.close()


if __name__ == "__main__":
    message = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Hola, soy TERO."
    speak(message)
