import os
from pathlib import Path
from dotenv import load_dotenv
import anthropic

from memory.db import init_db, save_message, get_history

load_dotenv(Path(__file__).parent.parent / "config" / ".env")

init_db()

_client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = (
    "Eres TERO, un asistente personal inteligente y adaptable. "
    "Responds always in the same language the user writes to you. "
    "Eres directo, útil y personalizado en cada respuesta."
)


def ask_tero(message: str) -> str:
    save_message("user", message)

    history = get_history(limit=20)
    response = _client.messages.create(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=history,
    )

    if not response.content:
        return "(Sin respuesta de la API)"

    reply = response.content[0].text
    save_message("assistant", reply)
    return reply
