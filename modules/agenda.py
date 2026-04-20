"""
Google Calendar integration para TERO.

Credenciales necesarias (una sola vez):
1. Ve a https://console.cloud.google.com/
2. Crea un proyecto (o usa uno existente) → "APIs y servicios" → "Habilitar APIs"
3. Busca "Google Calendar API" y habilítala
4. Ve a "Credenciales" → "Crear credenciales" → "ID de cliente OAuth 2.0"
5. Tipo de aplicación: "Aplicación de escritorio"
6. Descarga el JSON y guárdalo como config/credentials.json
7. La primera vez que corras get_events() o add_event() se abrirá el navegador
   para autorizar el acceso. El token se guarda en config/token.json y no
   vuelve a pedirse.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/calendar"]

_CONFIG = Path(__file__).parent.parent / "config"
_CREDENTIALS_FILE = _CONFIG / "credentials.json"
_TOKEN_FILE = _CONFIG / "token.json"

# ── autenticación ─────────────────────────────────────────────────────────────

def _get_service():
    creds = None

    if _TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(_TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not _CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"No se encontró {_CREDENTIALS_FILE}. "
                    "Consulta las instrucciones en modules/agenda.py para obtener las credenciales."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(_CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)

        _TOKEN_FILE.write_text(creds.to_json())

    return build("calendar", "v3", credentials=creds)


# ── funciones públicas ────────────────────────────────────────────────────────

def get_events(days: int = 7) -> list[dict]:
    """Retorna los próximos eventos de los siguientes `days` días."""
    service = _get_service()

    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)

    try:
        result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=now.isoformat(),
                timeMax=end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
                maxResults=50,
            )
            .execute()
        )
    except HttpError as e:
        raise RuntimeError(f"Error al consultar Google Calendar: {e}") from e

    events = []
    for item in result.get("items", []):
        start = item["start"].get("dateTime") or item["start"].get("date")
        end_t = item["end"].get("dateTime") or item["end"].get("date")
        events.append({
            "id":       item["id"],
            "title":    item.get("summary", "(sin título)"),
            "start":    start,
            "end":      end_t,
            "location": item.get("location", ""),
            "all_day":  "dateTime" not in item["start"],
        })
    return events


def add_event(title: str, date: str, time: str, duration_hours: float = 1) -> dict:
    """Crea un evento en el calendario primario.

    Args:
        title:          Nombre del evento.
        date:           Fecha en formato YYYY-MM-DD.
        time:           Hora de inicio en formato HH:MM (24h).
        duration_hours: Duración en horas (default 1).

    Returns:
        Diccionario con id, title y htmlLink del evento creado.
    """
    service = _get_service()

    start_dt = datetime.fromisoformat(f"{date}T{time}:00")
    end_dt = start_dt + timedelta(hours=duration_hours)

    local_tz = datetime.now(timezone.utc).astimezone().tzname() or "UTC"

    body = {
        "summary": title,
        "start": {"dateTime": start_dt.isoformat(), "timeZone": local_tz},
        "end":   {"dateTime": end_dt.isoformat(),   "timeZone": local_tz},
    }

    try:
        event = service.events().insert(calendarId="primary", body=body).execute()
    except HttpError as e:
        raise RuntimeError(f"Error al crear el evento: {e}") from e

    return {"id": event["id"], "title": event.get("summary"), "link": event.get("htmlLink")}


def format_events_for_tero(events: list[dict]) -> str:
    """Convierte la lista de eventos a texto natural para lectura en voz alta."""
    if not events:
        return "No tienes eventos programados en los próximos días."

    DAYS_ES = {
        "Monday": "lunes", "Tuesday": "martes", "Wednesday": "miércoles",
        "Thursday": "jueves", "Friday": "viernes", "Saturday": "sábado",
        "Sunday": "domingo",
    }
    MONTHS_ES = {
        1: "enero", 2: "febrero", 3: "marzo", 4: "abril",
        5: "mayo", 6: "junio", 7: "julio", 8: "agosto",
        9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre",
    }

    lines = [f"Tienes {len(events)} evento{'s' if len(events) != 1 else ''} próximo{'s' if len(events) != 1 else ''}:"]

    for ev in events:
        if ev["all_day"]:
            dt = datetime.fromisoformat(ev["start"])
            day_name = DAYS_ES.get(dt.strftime("%A"), dt.strftime("%A"))
            line = f"- {ev['title']}: {day_name} {dt.day} de {MONTHS_ES[dt.month]}, todo el día"
        else:
            dt = datetime.fromisoformat(ev["start"])
            day_name = DAYS_ES.get(dt.strftime("%A"), dt.strftime("%A"))
            line = f"- {ev['title']}: {day_name} {dt.day} de {MONTHS_ES[dt.month]} a las {dt.strftime('%H:%M')}"

        if ev.get("location"):
            line += f" en {ev['location']}"
        lines.append(line)

    return "\n".join(lines)
