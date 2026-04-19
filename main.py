import sys
import io
from core.brain import ask_tero

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def main():
    print("TERO activo. Escribe 'salir' para terminar.\n")
    while True:
        try:
            user_input = input("Tú: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nHasta luego.")
            break

        if not user_input:
            continue
        if user_input.lower() == "salir":
            print("TERO: Hasta luego.")
            break

        respuesta = ask_tero(user_input)
        print(f"TERO: {respuesta}\n")


if __name__ == "__main__":
    main()
