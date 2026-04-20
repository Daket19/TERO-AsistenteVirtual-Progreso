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

# ── detección de agenda ───────────────────────────────────────────────────────

_AGENDA_KEYWORDS = {
    "agenda", "agend", "calendario", "calendar", "horario",
    "evento", "eventos", "cita", "citas", "reunion", "reuniones",
    "turno", "turnos", "semana", "programado", "programados", "schedule",
}


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z\xe1\xe9\xed\xf3\xfa\xfc\xf1]+", text.lower()))


def _needs_agenda(text: str) -> bool:
    return bool(_words(text) & _AGENDA_KEYWORDS)


def _fetch_agenda_context() -> str:
    try:
        from modules.agenda import get_events, format_events_for_tero
        return format_events_for_tero(get_events(days=7))
    except FileNotFoundError:
        return "[Agenda no disponible: falta config/credentials.json]"
    except Exception as e:
        return f"[No se pudo consultar la agenda: {e}]"


# ── detección de control del PC ───────────────────────────────────────────────

_OPEN_RE  = re.compile(
    r"\b(abre|abrir|abrí|lanza|lanzar|inicia|iniciar|ejecuta|ejecutar|pon|poner)\b",
    re.IGNORECASE,
)
_CLOSE_RE = re.compile(
    r"\b(cierra|cerrar|cerr[aó]|mata|matar|termina|terminar|cierra|kill)\b",
    re.IGNORECASE,
)
_URL_RE   = re.compile(r"https?://\S+|www\.\S+")
_SYSINFO_RE = re.compile(
    r"\b(hora|tiempo|cpu|ram|memoria|bateria|bater[ií]a|sistema|info|rendimiento"
    r"|que horas|qu[eé] hora|battery|memory)\b",
    re.IGNORECASE,
)


def _handle_pc(text: str) -> str | None:
    """
    Intenta ejecutar un comando de PC. Devuelve un string con el resultado
    si se detectó un comando, o None si no aplica.
    """
    from modules.pc_ctrl import (
        open_app, open_url, close_app,
        get_system_info, format_system_info,
    )

    # ── información del sistema ───────────────────────────────────────────────
    if _SYSINFO_RE.search(text):
        return format_system_info(get_system_info())

    # ── abrir URL ─────────────────────────────────────────────────────────────
    url_match = _URL_RE.search(text)
    if url_match and _OPEN_RE.search(text):
        return open_url(url_match.group())

    # ── abrir aplicación ──────────────────────────────────────────────────────
    if _OPEN_RE.search(text):
        # Extraer el nombre después del verbo de apertura
        app = _OPEN_RE.sub("", text).strip(" .¿?¡!")
        app = re.sub(r"\b(el|la|los|las|un|una|por favor|porfavor)\b", "", app, flags=re.I).strip()
        if app:
            return open_app(app)

    # ── cerrar aplicación ─────────────────────────────────────────────────────
    if _CLOSE_RE.search(text):
        app = _CLOSE_RE.sub("", text).strip(" .¿?¡!")
        app = re.sub(r"\b(el|la|los|las|un|una|por favor|porfavor)\b", "", app, flags=re.I).strip()
        if app:
            return close_app(app)

    return None


# ── núcleo principal ──────────────────────────────────────────────────────────

def ask_tero(message: str) -> str:
    save_message("user", message)

    # Ejecutar acción de PC sin pasar por la LLM si la intención es clara
    pc_result = _handle_pc(message)
    if pc_result:
        save_message("assistant", pc_result)
        return pc_result

    system = SYSTEM_PROMPT
    if _needs_agenda(message):
        agenda_ctx = _fetch_agenda_context()
        system += f"\n\nAgenda del usuario (próximos 7 días):\n{agenda_ctx}"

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
