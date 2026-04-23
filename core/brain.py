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
    "Eres directo, util y personalizado en cada respuesta."
)

# ── utilidad ──────────────────────────────────────────────────────────────────

def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z\xe1\xe9\xed\xf3\xfa\xfc\xf1]+", text.lower()))


# ── rutinas ───────────────────────────────────────────────────────────────────

_ROUTINE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bbuen[oa]s?\s+d[ií]as?\b",   re.I), "buenos_dias"),
    (re.compile(r"\bbuen[oa]s?\s+noches?\b",     re.I), "buenas_noches"),
    (re.compile(r"\bmodo\s+estudio\b",            re.I), "modo_estudio"),
    (re.compile(r"\bmodo\s+descanso\b",           re.I), "modo_descanso"),
    (re.compile(r"\bmodo\s+concentraci[oó]n\b",  re.I), "modo_estudio"),
    (re.compile(r"\bmodo\s+trabajo\b",            re.I), "modo_estudio"),
    (re.compile(r"\bmodo\s+relax\b",              re.I), "modo_descanso"),
    (re.compile(r"\bactiva\s+modo\s+estudio\b",   re.I), "modo_estudio"),
    (re.compile(r"\bactiva\s+modo\s+descanso\b",  re.I), "modo_descanso"),
]


def _handle_routine(text: str) -> str | None:
    from modules.routines import buenos_dias, buenas_noches, modo_estudio, modo_descanso
    _ROUTINES = {
        "buenos_dias":   buenos_dias,
        "buenas_noches": buenas_noches,
        "modo_estudio":  modo_estudio,
        "modo_descanso": modo_descanso,
    }
    for pattern, name in _ROUTINE_PATTERNS:
        if pattern.search(text):
            return _ROUTINES[name]()
    return None


# ── agenda ────────────────────────────────────────────────────────────────────

_AGENDA_KEYWORDS = {
    "agenda", "calendario", "calendar", "horario", "evento", "eventos",
    "cita", "citas", "reunion", "reuniones", "turno", "turnos",
    "semana", "programado", "programados", "schedule",
}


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


# ── control del PC ────────────────────────────────────────────────────────────

_OPEN_RE    = re.compile(r"\b(abre|abrir|lanza|lanzar|inicia|iniciar|ejecuta|ejecutar|pon|poner)\b", re.I)
_CLOSE_RE   = re.compile(r"\b(cierra|cerrar|mata|matar|termina|terminar|kill)\b", re.I)
_URL_RE     = re.compile(r"https?://\S+|www\.\S+")
_SYSINFO_RE = re.compile(
    r"\b(hora|cpu|ram|memoria|bateria|batería|sistema|rendimiento|que\s+hora|qu[eé]\s+hora|battery|memory)\b",
    re.I,
)
_REFRESH_APPS_RE = re.compile(
    r"\b(actualiza|escanea|escanear|actualizar|refresca|refrescar)\b.{0,20}\b(apps?|programas?|aplicaciones?)\b"
    r"|\bescanea\s+(mis\s+)?programas?\b"
    r"|\bactualiza\s+(tus?\s+)?apps?\b",
    re.I,
)


# ── estudio / búsqueda ───────────────────────────────────────────────────────

_SEARCH_RE = re.compile(
    r"\b(busca(?:me)?|buscar|encuentra(?:me)?|busca\s+en\s+(?:internet|la\s+web|google))\b",
    re.I,
)
_EXPLAIN_RE = re.compile(
    r"\b(qu[eé]\s+es|explic[aá](?:me)?|explicar|define|definir|"
    r"qu[eé]\s+significa|c[oó]mo\s+funciona|qu[eé]\s+son)\b",
    re.I,
)
_QUIZ_RE = re.compile(
    r"\b(h[aá]z(?:me)?\s+(?:un\s+)?quiz(?:\s+sobre)?|"
    r"quiz(?:\s+sobre)?|"
    r"pr[eé]gunta(?:s|me)?\s+sobre|"
    r"pon(?:me)?\s+(?:un\s+)?(?:examen|test)(?:\s+sobre)?|"
    r"pr[uú][eé]b[aá]me(?:\s+sobre)?|"
    r"test(?:\s+sobre)?)\b",
    re.I,
)
_STOPWORDS_STUDY = re.compile(
    r"\b(el|la|los|las|un|una|sobre|acerca\s+de|del?|lo\s+que\s+es|"
    r"me\s+puedes|puedes|por\s+favor|porfavor|en\s+internet|en\s+la\s+web)\b",
    re.I,
)


def _extract_subject(text: str, trigger: re.Pattern) -> str:
    subject = trigger.sub("", text).strip(" .¿?¡!")
    subject = _STOPWORDS_STUDY.sub("", subject).strip()
    return re.sub(r"\s+", " ", subject).strip()


def _handle_study(text: str) -> str | None:
    from modules.study import buscar_web, explicar_concepto, hacer_quiz

    if _QUIZ_RE.search(text):
        tema = _extract_subject(text, _QUIZ_RE)
        if tema:
            return hacer_quiz(tema)

    if _EXPLAIN_RE.search(text):
        concepto = _extract_subject(text, _EXPLAIN_RE)
        if concepto:
            return explicar_concepto(concepto)

    if _SEARCH_RE.search(text):
        query = _extract_subject(text, _SEARCH_RE)
        if query:
            return buscar_web(query)

    return None


def _handle_pc(text: str) -> str | None:
    from modules.pc_ctrl import open_app, open_url, close_app, get_system_info, format_system_info, refresh_apps

    if _REFRESH_APPS_RE.search(text):
        return refresh_apps()

    if _SYSINFO_RE.search(text):
        return format_system_info(get_system_info())

    url_match = _URL_RE.search(text)
    if url_match and _OPEN_RE.search(text):
        return open_url(url_match.group())

    if _OPEN_RE.search(text):
        app = _OPEN_RE.sub("", text).strip(" .¿?¡!")
        app = re.sub(r"\b(el|la|los|las|un|una|por\s+favor|porfavor)\b", "", app, flags=re.I).strip()
        if app:
            return open_app(app)

    if _CLOSE_RE.search(text):
        app = _CLOSE_RE.sub("", text).strip(" .¿?¡!")
        app = re.sub(r"\b(el|la|los|las|un|una|por\s+favor|porfavor)\b", "", app, flags=re.I).strip()
        if app:
            return close_app(app)

    return None


# ── núcleo principal ──────────────────────────────────────────────────────────

def ask_tero(message: str) -> str:
    save_message("user", message)

    # 1. Rutinas (prioridad máxima — respuesta inmediata sin LLM)
    result = _handle_routine(message)

    # 2. Control del PC
    if result is None:
        result = _handle_pc(message)

    # 3. Estudio / búsqueda web
    if result is None:
        result = _handle_study(message)

    # 4. Llamada a Claude con contexto de agenda si aplica
    if result is None:
        system = SYSTEM_PROMPT
        if _needs_agenda(message):
            system += f"\n\nAgenda del usuario (proximos 7 dias):\n{_fetch_agenda_context()}"

        history = get_history(limit=20)
        response = _client.messages.create(
            model="claude-opus-4-7",
            max_tokens=1024,
            system=system,
            messages=history,
        )
        if not response.content:
            result = "(Sin respuesta de la API)"
        else:
            result = response.content[0].text

    save_message("assistant", result)
    return result
