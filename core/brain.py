import os
import re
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

_AGENDA_KEYWORDS = {
    "agenda", "agend", "calendario", "calendar", "horario",
    "evento", "eventos", "cita", "citas", "reunión", "reunion",
    "reuniones", "turno", "turnos", "semana", "hoy", "mañana",
    "programado", "programados", "schedule",
}


def _needs_agenda(text: str) -> bool:
    words = set(re.findall(r"[a-záéíóúüñ]+", text.lower()))
    return bool(words & _AGENDA_KEYWORDS)


def _fetch_agenda_context() -> str:
    try:
        from modules.agenda import get_events, format_events_for_tero
        events = get_events(days=7)
        return format_events_for_tero(events)
    except FileNotFoundError:
        return "[Agenda no disponible: falta config/credentials.json de Google Calendar]"
    except Exception as e:
        return f"[No se pudo consultar la agenda: {e}]"


def ask_tero(message: str) -> str:
    save_message("user", message)

    system = SYSTEM_PROMPT
    if _needs_agenda(message):
        agenda_ctx = _fetch_agenda_context()
        system += (
            f"\n\nAgenda del usuario para los próximos 7 días (usar como contexto):\n{agenda_ctx}"
        )

    history = get_history(limit=20)
    response = _client.messages.create(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=system,
        messages=history,
    )

    if not response.content:
        return "(Sin respuesta de la API)"

    reply = response.content[0].text
    save_message("assistant", reply)
    return reply
