import sys
import tempfile
import os

from gtts import gTTS
import pygame


def _ensure_mixer():
    if not pygame.mixer.get_init():
        pygame.mixer.init()


def speak(text: str) -> None:
    """Convierte texto a voz con gTTS y lo reproduce con pygame."""
    if not text or not text.strip():
        return

    tts = gTTS(text=text, lang="es")

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        tmp_path = f.name

    try:
        tts.save(tmp_path)
        _ensure_mixer()
        pygame.mixer.music.load(tmp_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(50)
    finally:
        pygame.mixer.music.unload()
        os.remove(tmp_path)


if __name__ == "__main__":
    message = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Hola, soy TERO."
    speak(message)
