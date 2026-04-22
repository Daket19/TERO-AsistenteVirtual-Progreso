"""
Rutinas automáticas de TERO.
Cada función devuelve el texto que TERO debe decir en voz alta.
"""

import re
import subprocess
import urllib.request
from datetime import datetime


def _ps(command: str, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        capture_output=capture,
        encoding="cp1252",
        errors="ignore",
    )


# ── clima ─────────────────────────────────────────────────────────────────────

def get_weather(city: str = "Lima") -> str:
    """Retorna clima actual en texto plano usando wttr.in."""
    try:
        url = f"https://wttr.in/{city}?format=3"
        raw = urllib.request.urlopen(url, timeout=5).read().decode("utf-8")
        # Eliminar emojis, normalizar espacios
        clean = re.sub(r"[^\x00-\x7F\xc0-\xff\xb0]+", "", raw).strip()
        clean = re.sub(r"\s+", " ", clean)
        return clean or raw.strip()
    except Exception as e:
        return f"(clima no disponible: {e})"


# ── Focus Assist ──────────────────────────────────────────────────────────────

def _set_focus_assist(level: int) -> None:
    """0 = off, 1 = solo alarmas, 2 = solo prioridad."""
    key = (
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\CloudStore"
        r"\Store\Cache\DefaultAccount\$$windows.data.notifications.quiethourssettings"
        r"\Current\Data"
    )
    _ps(
        f"Set-ItemProperty -Path '{key}' -Name 'Data' -Value {level} "
        f"-ErrorAction SilentlyContinue"
    )


# ── rutinas ───────────────────────────────────────────────────────────────────

def modo_estudio() -> str:
    """Silencia notificaciones, abre VS Code y Spotify, activa concentracion."""
    from modules.pc_ctrl import open_app

    _set_focus_assist(2)
    open_app("vscode")
    open_app("spotify")

    hora = datetime.now().strftime("%H:%M")
    return (
        f"Modo estudio activado. Son las {hora}. "
        "Abri VS Code y Spotify. Las notificaciones estan silenciadas. "
        "Concentrate, tu puedes."
    )


def modo_descanso() -> str:
    """Cierra apps de trabajo y abre YouTube."""
    from modules.pc_ctrl import close_app, open_url

    for app in ["vscode", "word", "excel", "powerpoint"]:
        close_app(app)

    _set_focus_assist(0)
    open_url("https://www.youtube.com")

    return (
        "Modo descanso activado. Cerre las apps de trabajo y abri YouTube. "
        "Las notificaciones estan restauradas. Tomaté un descanso, te lo mereces."
    )


def buenas_noches() -> str:
    """Resumen del dia con eventos del calendario y despedida."""
    hora = datetime.now().strftime("%H:%M")
    partes = [f"Son las {hora}."]

    try:
        from modules.agenda import get_events, format_events_for_tero
        events_hoy = get_events(days=1)
        if events_hoy:
            partes.append("Hoy tuviste: " + format_events_for_tero(events_hoy))
        else:
            partes.append("Hoy no tuviste eventos en el calendario.")
    except Exception:
        pass

    partes.append("Buenas noches. Que descanses.")
    return " ".join(partes)


def buenos_dias() -> str:
    """Saludo matutino con hora, clima de Lima y eventos del dia."""
    hora  = datetime.now().strftime("%H:%M")
    clima = get_weather("Lima")

    DAYS_ES = {
        "Monday": "lunes", "Tuesday": "martes", "Wednesday": "miercoles",
        "Thursday": "jueves", "Friday": "viernes", "Saturday": "sabado",
        "Sunday": "domingo",
    }
    MONTHS_ES = {
        "January": "enero", "February": "febrero", "March": "marzo",
        "April": "abril", "May": "mayo", "June": "junio",
        "July": "julio", "August": "agosto", "September": "septiembre",
        "October": "octubre", "November": "noviembre", "December": "diciembre",
    }
    dia = datetime.now().strftime("%A %d de %B")
    for en, es in {**DAYS_ES, **MONTHS_ES}.items():
        dia = dia.replace(en, es)

    partes = [
        f"Buenos dias. Son las {hora}, hoy es {dia}.",
        f"El clima en Lima: {clima}.",
    ]

    try:
        from modules.agenda import get_events, format_events_for_tero
        events = get_events(days=1)
        partes.append(format_events_for_tero(events) if events else "No tienes eventos agendados para hoy.")
    except Exception:
        pass

    partes.append("Que tengas un excelente dia.")
    return " ".join(partes)
