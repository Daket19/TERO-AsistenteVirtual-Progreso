import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from core.brain import ask_tero
from core.voice_out import speak

EXIT_WORDS = {"salir", "adiós", "adios", "chao", "chau", "exit", "quit"}


def _get_mode() -> str:
    """Devuelve 'voice' si se pasó --voice, si no 'text'."""
    return "voice" if "--voice" in sys.argv else "text"


def _input_text() -> str:
    try:
        return input("Tú: ").strip()
    except (EOFError, KeyboardInterrupt):
        return None


def _input_voice() -> str:
    from core.voice_in import listen
    return listen()


def main():
    mode = _get_mode()

    if mode == "text":
        print("TERO activo en modo texto. Escribe 'salir' para terminar.")
        print("(Para modo voz ejecuta: python main.py --voice)\n")
    else:
        print("TERO activo en modo voz. Di 'salir' o 'adiós' para terminar.\n")

    speak("Hola, soy TERO. ¿En qué te puedo ayudar?")

    while True:
        try:
            texto = _input_voice() if mode == "voice" else _input_text()
        except KeyboardInterrupt:
            texto = None

        if texto is None:
            print("\nInterrumpido por el usuario.")
            speak("Hasta luego.")
            break

        if not texto:
            continue

        if mode == "voice":
            print(f"Tú: {texto}")

        if any(word in texto.lower() for word in EXIT_WORDS):
            speak("Hasta luego.")
            print("TERO: Hasta luego.")
            break

        try:
            respuesta = ask_tero(texto)
        except Exception as e:
            respuesta = f"Hubo un error: {e}"
        print(f"TERO: {respuesta}\n")
        speak(respuesta)


if __name__ == "__main__":
    main()
