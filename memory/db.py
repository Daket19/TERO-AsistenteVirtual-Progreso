import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


def _resolve_db_path() -> str:
    # Bajo Windows Python (os.name == 'nt') la DB debe vivir en un directorio
    # local de Windows para que SQLite pueda crear archivos de lock.
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", os.environ.get("TEMP", "C:\\Temp")))
        db_dir = base / "tero"
        db_dir.mkdir(parents=True, exist_ok=True)
        return str(db_dir / "tero.db")
    # En Linux nativo la ruta del proyecto funciona directamente.
    return str(Path(__file__).parent / "tero.db")


DB_PATH = _resolve_db_path()


@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with _db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversaciones (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                rol       TEXT    NOT NULL CHECK(rol IN ('user', 'assistant')),
                mensaje   TEXT    NOT NULL,
                fecha     TEXT    NOT NULL
            )
        """)


def save_message(role: str, content: str) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT INTO conversaciones (rol, mensaje, fecha) VALUES (?, ?, ?)",
            (role, content, datetime.utcnow().isoformat()),
        )


def get_history(limit: int = 20) -> list[dict]:
    """Retorna los últimos `limit` mensajes en orden cronológico."""
    with _db() as conn:
        rows = conn.execute(
            "SELECT rol, mensaje FROM conversaciones ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [{"role": row["rol"], "content": row["mensaje"]} for row in reversed(rows)]
