# TERO - Asistente Virtual por Voz

**TERO** (*Total Engine for Responsive Operations*) es un asistente personal de inteligencia artificial controlado por voz, desarrollado en Python. Integra reconocimiento de voz, un modelo de lenguaje y herramientas de productividad para apoyar tareas diarias, rutinas y estudio.

**Estado del proyecto:** en desarrollo. Algunas funcionalidades se encuentran en construcción o depuración.

## Características

- **Entrada de voz:** transcripción de audio mediante Whisper.
- **Salida de voz:** respuestas habladas con edge-tts.
- **Motor de IA:** conversación y razonamiento mediante la API de Claude.
- **Memoria persistente:** almacenamiento de historial y datos en SQLite.
- **Google Calendar:** consulta y gestión de eventos.
- **Control del PC:** apertura de aplicaciones y ejecución de acciones.
- **Rutinas:** secuencias de acciones automatizadas.
- **Herramientas de estudio:** apoyo para organizar y repasar contenido.

## Tecnologías

| Área | Herramienta |
|---|---|
| Lenguaje | Python |
| Reconocimiento de voz | Whisper |
| Síntesis de voz | edge-tts |
| Modelo de lenguaje | Claude API (Anthropic) |
| Base de datos | SQLite |
| Integraciones | Google Calendar API |
| Entorno | Windows y WSL2 |

## Estructura del proyecto

```
TERO/
├── .claude/          # Configuración de Claude Code
├── config/           # Configuración del asistente
├── core/             # Núcleo y lógica principal
├── memory/           # Memoria persistente (SQLite)
├── modules/          # Módulos: voz, control del PC, rutinas, estudio
├── tools/            # Herramientas y utilidades
├── main.py           # Punto de entrada
└── requirements.txt  # Dependencias
```

## Instalación

```bash
git clone https://github.com/Daket19/TERO-AsistenteVirtual-Progreso.git
cd TERO-AsistenteVirtual-Progreso
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Configuración

Crear un archivo `.env` en la raíz del proyecto con las credenciales necesarias. Este archivo no debe subirse al repositorio.

```env
ANTHROPIC_API_KEY=tu_clave_aqui
```

Para la integración con Google Calendar, descargar las credenciales OAuth desde Google Cloud Console y ubicarlas en la carpeta `config/`.

## Uso

```bash
python main.py            # modo texto
python main.py --voice    # modo voz
```

## Hoja de ruta

- [x] Núcleo del asistente con la API de Claude
- [x] Memoria persistente con SQLite
- [x] Integración con Google Calendar
- [x] Módulos de rutinas y herramientas de estudio
- [ ] Depuración de la entrada de voz en modo `--voice`
- [ ] Mejoras en el control del PC
- [ ] Pruebas y documentación por módulo

## Autor

**Juan Pablo Seminario Bernal**
Estudiante de Ingeniería de Sistemas de Información, Universidad San Ignacio de Loyola
