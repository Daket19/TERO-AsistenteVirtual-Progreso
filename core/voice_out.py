import asyncio
import os
import sys
import tempfile
import time

import edge_tts
import pygame

VOICE = "es-ES-AlvaroNeural"


async def _synthesize(text: str, path: str) -> None:
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(path)


def speak(text: str) -> None:
    """Convierte texto a voz con edge-tts y lo reproduce con pygame."""
    if not text or not text.strip():
        return

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp_path = f.name

        # Loop propio: no colisiona con ningún event loop externo que esté corriendo
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_synthesize(text, tmp_path))
        finally:
            loop.close()

        # Inicializar el mixer siempre desde cero (quit() lo limpia al final)
        pygame.mixer.init()
        pygame.mixer.music.load(tmp_path)
        pygame.mixer.music.play()

        # time.sleep en lugar de pygame.time: no requiere pygame.init() completo
        deadline = time.monotonic() + 60
        while pygame.mixer.music.get_busy():
            if time.monotonic() > deadline:
                pygame.mixer.music.stop()
                break
            time.sleep(0.05)

    except Exception:
        pass
    finally:
        # Limpiar el mixer por completo para que el próximo speak() empiece limpio
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
            pygame.mixer.quit()
        except Exception:
            pass
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


if __name__ == "__main__":
    message = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Hola, soy TERO."
    speak(message)