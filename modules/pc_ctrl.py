"""
Control del PC Windows desde WSL2 mediante PowerShell y subprocess.
Todas las llamadas a Windows se hacen via powershell.exe o cmd.exe.
"""

import difflib
import json
import pathlib
import re
import subprocess
from datetime import datetime

import psutil

# ── Ruta del cache de apps ────────────────────────────────────────────────────

_CACHE_PATH = pathlib.Path(__file__).resolve().parent.parent / "config" / "apps_cache.json"

# ── URLs para servicios web ───────────────────────────────────────────────────

_URL_MAP = {
    "gmail":           "https://mail.google.com",
    "google mail":     "https://mail.google.com",
    "correo":          "https://mail.google.com",
    "youtube":         "https://www.youtube.com",
    "yt":              "https://www.youtube.com",
    "netflix":         "https://www.netflix.com",
    "instagram":       "https://www.instagram.com",
    "twitter":         "https://twitter.com",
    "x":               "https://x.com",
    "facebook":        "https://www.facebook.com",
    "fb":              "https://www.facebook.com",
    "whatsapp web":    "https://web.whatsapp.com",
    "reddit":          "https://www.reddit.com",
    "github":          "https://github.com",
    "google":          "https://www.google.com",
    "maps":            "https://maps.google.com",
    "google maps":     "https://maps.google.com",
    "drive":           "https://drive.google.com",
    "google drive":    "https://drive.google.com",
    "docs":            "https://docs.google.com",
    "google docs":     "https://docs.google.com",
    "sheets":          "https://sheets.google.com",
    "google sheets":   "https://sheets.google.com",
    "translate":       "https://translate.google.com",
    "traductor":       "https://translate.google.com",
    "amazon":          "https://www.amazon.com",
    "twitch":          "https://www.twitch.tv",
    "linkedin":        "https://www.linkedin.com",
    "outlook":         "https://outlook.live.com",
    "hotmail":         "https://outlook.live.com",
    "chatgpt":         "https://chat.openai.com",
    "chat gpt":        "https://chat.openai.com",
    "tiktok":          "https://www.tiktok.com",
    "pinterest":       "https://www.pinterest.com",
    "mercado libre":   "https://www.mercadolibre.com.ar",
    "mercadolibre":    "https://www.mercadolibre.com.ar",
    "wikipedia":       "https://es.wikipedia.org",
    "stackoverflow":   "https://stackoverflow.com",
    "claude":          "https://claude.ai",
    "gemini":          "https://gemini.google.com",
    "notion":          "https://www.notion.so",
    "trello":          "https://trello.com",
    "canva":           "https://www.canva.com",
    "figma":           "https://www.figma.com",
    "spotify web":     "https://open.spotify.com",
    "soundcloud":      "https://soundcloud.com",
    "disney":          "https://www.disneyplus.com",
    "disney plus":     "https://www.disneyplus.com",
    "prime video":     "https://www.primevideo.com",
    "amazon prime":    "https://www.primevideo.com",
    "hbo":             "https://www.max.com",
    "max":             "https://www.max.com",
    "paypal":          "https://www.paypal.com",
    "binance":         "https://www.binance.com",
    "yahoo":           "https://www.yahoo.com",
    "ebay":            "https://www.ebay.com",
}

# ── mapa de nombres amigables → ejecutable Windows ───────────────────────────

_APP_MAP = {
    "chrome":                    "chrome.exe",
    "google chrome":             "chrome.exe",
    "firefox":                   "firefox.exe",
    "edge":                      "msedge.exe",
    "microsoft edge":            "msedge.exe",
    "spotify":                   "spotify.exe",
    "discord":                   "discord.exe",
    "telegram":                  "telegram.exe",
    "whatsapp":                  "whatsapp.exe",
    "vscode":                    "code.exe",
    "vs code":                   "code.exe",
    "visual studio code":        "code.exe",
    "notepad":                   "notepad.exe",
    "bloc de notas":             "notepad.exe",
    "calculadora":               "calc.exe",
    "calculator":                "calc.exe",
    "explorador":                "explorer.exe",
    "explorer":                  "explorer.exe",
    "paint":                     "mspaint.exe",
    "word":                      "winword.exe",
    "excel":                     "excel.exe",
    "powerpoint":                "powerpnt.exe",
    "task manager":              "taskmgr.exe",
    "administrador de tareas":   "taskmgr.exe",
    "terminal":                  "wt.exe",
    "cmd":                       "cmd.exe",
    "powershell":                "powershell.exe",
    "vlc":                       "vlc.exe",
    "zoom":                      "zoom.exe",
    "teams":                     "teams.exe",
    "microsoft teams":           "teams.exe",
    "slack":                     "slack.exe",
    "steam":                     "steam.exe",
    "obs":                       "obs64.exe",
    "obs studio":                "obs64.exe",
    "brave":                     "brave.exe",
    "opera":                     "opera.exe",
    "7zip":                      "7zFM.exe",
    "7-zip":                     "7zFM.exe",
    "winrar":                    "winrar.exe",
    "postman":                   "Postman.exe",
    "git bash":                  "git-bash.exe",
    "snipping tool":             "SnippingTool.exe",
    "recortes":                  "SnippingTool.exe",
    "reloj":                     "clock.exe",
}

# Directorios de Windows donde buscar ejecutables, en orden de probabilidad
_SEARCH_DIRS = [
    "$env:ProgramFiles",
    "${env:ProgramFiles(x86)}",
    "$env:LOCALAPPDATA",
    "$env:APPDATA",
    "$env:ProgramData",
]

# ── helpers internos ──────────────────────────────────────────────────────────

def _ps(command: str, capture: bool = False) -> subprocess.CompletedProcess:
    """Ejecuta un comando en PowerShell de Windows."""
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        stdin=subprocess.DEVNULL,
        capture_output=capture,
        encoding="utf-8",
        errors="ignore",
    )


def _clean_name(name: str) -> str:
    """Normaliza un nombre de app para usarlo como clave de busqueda."""
    name = name.lower().strip()
    name = re.sub(r"\s+v?\d[\d.]*\b", "", name)   # quitar versiones: "2024", "v1.2.3"
    name = re.sub(r"\s*\(.*?\)", "", name)          # quitar "(x86)", "(64-bit)", etc.
    name = re.sub(r"\s+", " ", name).strip()
    return name


def _load_cache() -> dict:
    """Carga el cache de apps desde disco. Retorna dict vacio si no existe."""
    if not _CACHE_PATH.exists():
        return {}
    try:
        data = json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if not k.startswith("_")}
    except Exception:
        return {}


def _fuzzy_lookup(query: str, cache: dict) -> tuple | None:
    """
    Busca en el cache por similitud. Retorna (nombre_clave, ruta) o None.
    Pasos: coincidencia exacta -> substring -> difflib 0.70 -> difflib 0.55
    """
    if not cache:
        return None
    q = query.lower().strip()
    keys = list(cache.keys())

    # 1. Exacta en cache normalizado
    if q in cache:
        return q, cache[q]

    # 2. Substring en cualquier direccion: "photoshop" dentro de "adobe photoshop"
    for k in keys:
        if q in k or k in q:
            return k, cache[k]

    # 3. difflib con dos umbrales (mayor primero para preferir coincidencias mas seguras)
    for cutoff in (0.70, 0.55):
        matches = difflib.get_close_matches(q, keys, n=1, cutoff=cutoff)
        if matches:
            return matches[0], cache[matches[0]]

    return None


def _find_exe(name: str) -> str:
    """
    Busca un ejecutable en Windows. Retorna la ruta completa o cadena vacia.
    Estrategia: 1) Get-Command (PATH de Windows), 2) directorios comunes.
    """
    exe = name if name.endswith(".exe") else name + ".exe"

    result = _ps(
        f"$c = Get-Command '{exe}' -ErrorAction SilentlyContinue; if ($c) {{ $c.Source }}",
        capture=True,
    )
    path = result.stdout.strip()
    if path:
        return path

    dirs_expr = ", ".join(f'"{d}"' for d in _SEARCH_DIRS)
    ps_search = (
        f"$dirs = @({dirs_expr}); "
        f"$found = foreach ($d in $dirs) {{ "
        f"  if (Test-Path $d) {{ "
        f"    Get-ChildItem -Path $d -Filter '{exe}' -Recurse "
        f"      -ErrorAction SilentlyContinue -Depth 5 "
        f"    | Select-Object -First 1 -ExpandProperty FullName "
        f"  }} "
        f"}}; "
        f"($found | Where-Object {{ $_ }} | Select-Object -First 1)"
    )
    result = _ps(ps_search, capture=True)
    return result.stdout.strip()


# ── escaneo e indexado de apps instaladas ────────────────────────────────────

# Script PowerShell que extrae nombre->ejecutable de cuatro fuentes
_SCAN_SCRIPT = r"""
$out = @{}
$skipExe = [regex]'(?i)unins|setup|update|crash|helper|redist|install|squirrel|patch'

# --- 1. Registro: HKLM 64-bit, HKLM 32-bit (Wow6432Node), HKCU ---
$regPaths = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
foreach ($rp in $regPaths) {
    Get-ItemProperty $rp -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName } |
    ForEach-Object {
        $exe = $null
        if ($_.DisplayIcon) {
            $raw = (($_.DisplayIcon -split ',')[0]).Trim().Trim('"')
            if ($raw -match '\.exe$' -and (Test-Path $raw -PathType Leaf)) {
                $exe = $raw
            }
        }
        if (-not $exe -and $_.InstallLocation -and (Test-Path $_.InstallLocation -PathType Container)) {
            $f = Get-ChildItem $_.InstallLocation -Filter '*.exe' -ErrorAction SilentlyContinue |
                 Where-Object { -not $skipExe.IsMatch($_.Name) } |
                 Select-Object -First 1
            if ($f) { $exe = $f.FullName }
        }
        if ($exe) { $out[$_.DisplayName.Trim()] = $exe }
    }
}

# --- 2. Program Files, Program Files (x86) y AppData\Local\Programs ---
$scanDirs = @(
    $env:ProgramFiles,
    ${env:ProgramFiles(x86)},
    "$env:LOCALAPPDATA\Programs",
    "$env:APPDATA\Programs"
) | Where-Object { $_ -and (Test-Path $_) }

foreach ($dir in $scanDirs) {
    Get-ChildItem $dir -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $folder = $_
        if ($out.ContainsKey($folder.Name)) { return }
        $candidates = Get-ChildItem $folder.FullName -Filter '*.exe' -ErrorAction SilentlyContinue |
                      Where-Object { -not $skipExe.IsMatch($_.Name) }
        # Prefiere un .exe con el mismo nombre que la carpeta
        $best = $candidates | Where-Object { $_.BaseName -ieq $folder.Name } | Select-Object -First 1
        if (-not $best) { $best = $candidates | Select-Object -First 1 }
        if ($best) { $out[$folder.Name] = $best.FullName }
    }
}

# --- 3. AppData\Local (aplicaciones Electron/portables sin subcarpeta propia) ---
$localApp = $env:LOCALAPPDATA
if (Test-Path $localApp) {
    Get-ChildItem $localApp -Filter '*.exe' -ErrorAction SilentlyContinue |
    Where-Object { -not $skipExe.IsMatch($_.Name) } |
    ForEach-Object {
        if (-not $out.ContainsKey($_.BaseName)) { $out[$_.BaseName] = $_.FullName }
    }
}

# --- 4. Accesos directos del Menu Inicio (resuelve .lnk -> .exe) ---
try {
    $wsh = New-Object -ComObject WScript.Shell
    @(
        "$env:APPDATA\Microsoft\Windows\Start Menu\Programs",
        "$env:ProgramData\Microsoft\Windows\Start Menu\Programs"
    ) | ForEach-Object {
        if (Test-Path $_) {
            Get-ChildItem $_ -Filter '*.lnk' -Recurse -ErrorAction SilentlyContinue |
            ForEach-Object {
                try {
                    $sc = $wsh.CreateShortcut($_.FullName)
                    $t  = $sc.TargetPath
                    if ($t -and $t -match '\.exe$' -and (Test-Path $t -PathType Leaf)) {
                        $out[$_.BaseName] = $t
                    }
                } catch {}
            }
        }
    }
} catch {}

$out | ConvertTo-Json -Compress -Depth 1
"""


def scan_installed_apps() -> dict:
    """
    Escanea todas las apps instaladas en Windows y guarda el cache.
    Fuentes: registro HKLM/HKCU y accesos directos del Menu Inicio.
    Retorna el dict normalizado {nombre: ruta}.
    """
    result = _ps(_SCAN_SCRIPT, capture=True)
    raw = result.stdout.strip()

    if not raw:
        return {}

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}

    cache: dict = {}
    for display_name, path in data.items():
        if not display_name or not path:
            continue
        key = _clean_name(display_name)
        if key and path not in ("", None):
            # Guardar con clave normalizada; si colisiona preferir la mas corta (menos generico)
            if key not in cache or len(display_name) < len(key):
                cache[key] = path

    # Metadata para saber cuando se actualizo por ultima vez
    cache["_updated"] = datetime.now().isoformat(timespec="seconds")
    cache["_total"] = len(cache) - 2  # descontar _updated y _total

    _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    _CACHE_PATH.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return {k: v for k, v in cache.items() if not k.startswith("_")}


def refresh_apps() -> str:
    """Actualiza el cache de apps instaladas y retorna un resumen."""
    cache = scan_installed_apps()
    if not cache:
        return "No pude escanear las aplicaciones. Verifica que PowerShell este disponible."
    return f"Cache actualizado. Encontre {len(cache)} aplicaciones instaladas en tu PC."


# ── funciones publicas ────────────────────────────────────────────────────────

def open_app(app_name: str) -> str:
    """
    Abre una app o servicio web por nombre amigable.
    Orden: URL -> _APP_MAP -> PATH directo -> _find_exe -> cache fuzzy.
    """
    key = app_name.lower().strip()

    # 1. Servicios web con URL predefinida
    url = _URL_MAP.get(key)
    if url:
        _ps(f"Start-Process '{url}'")
        return f"Abriendo {app_name} en el navegador."

    # 2. Ejecutable conocido en _APP_MAP
    exe = _APP_MAP.get(key)
    if exe:
        result = _ps(f"Start-Process '{exe}'")
        if result.returncode == 0:
            return f"Abriendo {app_name}."

    # 3. Intento directo con el nombre (puede estar en PATH de Windows)
    candidate = key if key.endswith(".exe") else key + ".exe"
    result = _ps(f"Start-Process '{candidate}'")
    if result.returncode == 0:
        return f"Abriendo {app_name}."

    # 4. Busqueda en directorios comunes del sistema
    search_targets = list(dict.fromkeys(filter(None, [exe, candidate])))
    for target in search_targets:
        found_path = _find_exe(target)
        if found_path:
            safe_path = found_path.replace("'", "''")
            _ps(f"Start-Process '{safe_path}'")
            return f"Abriendo {app_name}."

    # 5. Cache de apps instaladas con busqueda fuzzy por nombre
    cache = _load_cache()
    match = _fuzzy_lookup(key, cache)
    if match:
        matched_key, path = match
        safe_path = path.replace("'", "''")
        result = _ps(f"Start-Process '{safe_path}'")
        if result.returncode == 0:
            return f"Abriendo {app_name}."

    # Si hay cache vacio, sugerir escanear
    hint = (
        " Prueba decirme 'escanea mis programas' para que aprenda las apps de tu PC."
        if not cache else ""
    )
    return (
        f"No encontre '{app_name}' en tu PC ni en mis listas de sitios web.{hint} "
        f"O dime el nombre exacto del ejecutable, por ejemplo: 'abre miapp.exe'."
    )


def open_url(url: str) -> str:
    """Abre una URL en el navegador predeterminado de Windows."""
    safe = url.replace("'", "")
    _ps(f"Start-Process '{safe}'")
    return f"Abriendo {url} en el navegador."


def close_app(app_name: str) -> str:
    """Cierra una aplicacion por nombre amigable o nombre de proceso."""
    key = app_name.lower().strip()
    exe = _APP_MAP.get(key, key if key.endswith(".exe") else key + ".exe")
    proc_name = exe.replace(".exe", "")

    result = _ps(
        f"$p = Get-Process -Name '{proc_name}' -ErrorAction SilentlyContinue; "
        f"if ($p) {{ $p | Stop-Process -Force; 'ok' }} else {{ 'not_found' }}",
        capture=True,
    )
    if "ok" in result.stdout:
        return f"{app_name} cerrado."
    return f"No encontre ningun proceso '{app_name}' ejecutandose."


def get_system_info() -> dict:
    """Retorna informacion del sistema: hora, bateria, CPU y RAM."""
    now = datetime.now()
    info = {
        "time":      now.strftime("%H:%M"),
        "date":      now.strftime("%A %d de %B de %Y"),
        "cpu_pct":   psutil.cpu_percent(interval=0.5),
        "ram_pct":   psutil.virtual_memory().percent,
        "ram_used":  round(psutil.virtual_memory().used / 1024 ** 3, 1),
        "ram_total": round(psutil.virtual_memory().total / 1024 ** 3, 1),
        "battery":   None,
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
        lines.append(f"Bateria al {bat['percent']}% ({estado}).")
    return " ".join(lines)