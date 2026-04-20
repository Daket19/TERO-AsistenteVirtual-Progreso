"""
Control del PC Windows desde WSL2 mediante PowerShell y subprocess.
Todas las llamadas a Windows se hacen vía powershell.exe o cmd.exe.
"""

import re
import subprocess
from datetime import datetime

import psutil

# ── mapa de nombres amigables → ejecutable / ruta Windows ────────────────────

_APP_MAP = {
    "chrome":        "chrome.exe",
    "google chrome": "chrome.exe",
    "firefox":       "firefox.exe",
    "edge":          "msedge.exe",
    "microsoft edge":"msedge.exe",
    "spotify":       "spotify.exe",
    "discord":       "discord.exe",
    "telegram":      "telegram.exe",
    "whatsapp":      "whatsapp.exe",
    "vscode":        "code.exe",
    "vs code":       "code.exe",
    "visual studio code": "code.exe",
    "notepad":       "notepad.exe",
    "bloc de notas": "notepad.exe",
    "calculadora":   "calc.exe",
    "calculator":    "calc.exe",
    "explorador":    "explorer.exe",
    "explorer":      "explorer.exe",
    "paint":         "mspaint.exe",
    "word":          "winword.exe",
    "excel":         "excel.exe",
    "powerpoint":    "powerpnt.exe",
    "task manager":  "taskmgr.exe",
    "administrador de tareas": "taskmgr.exe",
    "terminal":      "wt.exe",
    "cmd":           "cmd.exe",
    "powershell":    "powershell.exe",
    "vlc":           "vlc.exe",
    "zoom":          "zoom.exe",
    "teams":         "teams.exe",
    "slack":         "slack.exe",
    "steam":         "steam.exe",
    "obs":           "obs64.exe",
}


def _ps(command: str, capture: bool = False) -> subprocess.CompletedProcess:
    """Ejecuta un comando en PowerShell de Windows."""
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        capture_output=capture,
        encoding="cp1252",
        errors="ignore",
    )


# ── funciones públicas ────────────────────────────────────────────────────────

def open_app(app_name: str) -> str:
    """Abre una aplicación por nombre amigable o ejecutable directo."""
    key = app_name.lower().strip()
    exe = _APP_MAP.get(key, key if key.endswith(".exe") else key + ".exe")

    result = _ps(f"Start-Process '{exe}'")
    if result.returncode == 0:
        return f"Abriendo {app_name}."
    # Fallback: buscar en el PATH de Windows con where.exe
    found = _ps(f"(Get-Command '{exe}' -ErrorAction SilentlyContinue).Source", capture=True)
    path = found.stdout.strip()
    if path:
        _ps(f"Start-Process '{path}'")
        return f"Abriendo {app_name}."
    return f"No encontré la aplicación '{app_name}'. Verifica que esté instalada."


def open_url(url: str) -> str:
    """Abre una URL en el navegador predeterminado de Windows."""
    safe = url.replace("'", "")
    _ps(f"Start-Process '{safe}'")
    return f"Abriendo {url} en el navegador."


def close_app(app_name: str) -> str:
    """Cierra una aplicación por nombre amigable o nombre de proceso."""
    key = app_name.lower().strip()
    exe = _APP_MAP.get(key, key if key.endswith(".exe") else key + ".exe")
    proc_name = exe.replace(".exe", "")

    result = _ps(
        f"$p = Get-Process -Name '{proc_name}' -ErrorAction SilentlyContinue; "
        f"if ($p) {{ $p | Stop-Process -Force; 'ok' }} else {{ 'not_found' }}",
        capture=True,
    )
    output = result.stdout.strip()
    if "ok" in output:
        return f"{app_name} cerrado."
    return f"No encontré ningún proceso '{app_name}' ejecutándose."


def get_system_info() -> dict:
    """Retorna información del sistema: hora, batería, CPU y RAM."""
    now = datetime.now()
    info = {
        "time":     now.strftime("%H:%M"),
        "date":     now.strftime("%A %d de %B de %Y"),
        "cpu_pct":  psutil.cpu_percent(interval=0.5),
        "ram_pct":  psutil.virtual_memory().percent,
        "ram_used": round(psutil.virtual_memory().used / 1024 ** 3, 1),
        "ram_total":round(psutil.virtual_memory().total / 1024 ** 3, 1),
        "battery":  None,
    }

    bat = psutil.sensors_battery()
    if bat:
        info["battery"] = {
            "percent":   round(bat.percent),
            "plugged":   bat.power_plugged,
            "secs_left": bat.secsleft if bat.secsleft != psutil.POWER_TIME_UNLIMITED else None,
        }

    return info


def format_system_info(info: dict) -> str:
    """Convierte get_system_info() a texto natural."""
    lines = [
        f"Son las {info['time']}.",
        f"CPU al {info['cpu_pct']}%.",
        f"RAM: {info['ram_used']} GB usados de {info['ram_total']} GB ({info['ram_pct']}%).",
    ]
    bat = info.get("battery")
    if bat:
        estado = "cargando" if bat["plugged"] else "descargando"
        lines.append(f"Batería al {bat['percent']}% ({estado}).")
    return " ".join(lines)
