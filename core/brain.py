import os
from pathlib import Path
from dotenv import load_dotenv
import anthropic

load_dotenv(Path(__file__).parent.parent / "config" / ".env")

_client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = (
    "Eres TERO, un asistente personal inteligente y adaptable. "
    "Responds always in the same language the user writes to you. "
    "Eres directo, útil y personalizado en cada respuesta."
)


def ask_tero(message: str) -> str:
    response = _client.messages.create(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": message}],
    )
    if not response.content:
        return "(Sin respuesta de la API)"
    return response.content[0].text
