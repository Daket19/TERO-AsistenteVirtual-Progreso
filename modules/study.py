"""
Módulo de estudio: búsqueda web (DuckDuckGo), explicación de conceptos y quizzes.
Las funciones LLM usan Claude Haiku con prompts enfocados para respuestas rápidas.
"""

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
import anthropic

load_dotenv(Path(__file__).resolve().parent.parent / "config" / ".env")

_client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

_DDG_API = (
    "https://api.duckduckgo.com/?q={}&format=json"
    "&no_html=1&skip_disambig=1&kl=es-es"
)


def buscar_web(query: str) -> str:
    """
    Busca en DuckDuckGo Instant Answer API (sin API key) y retorna
    un resumen con los primeros 3 resultados relevantes.
    """
    url = _DDG_API.format(urllib.parse.quote(query))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "TERO/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return f"No pude conectarme para buscar '{query}': {e}"

    results: list[str] = []

    # Respuesta directa (definición, cálculo, conversión, etc.)
    if data.get("Answer"):
        results.append(data["Answer"])

    # Abstract (Wikipedia u otras fuentes)
    if data.get("AbstractText") and len(results) < 3:
        src = data.get("AbstractSource", "Web")
        results.append(f"**{src}**: {data['AbstractText'][:300]}")

    # Temas relacionados (hasta completar 3)
    for item in data.get("RelatedTopics", []):
        if len(results) >= 3:
            break
        if isinstance(item, dict) and item.get("Text"):
            results.append(f"• {item['Text'][:200]}")

    if not results:
        return (
            f"No encontré resultados directos para '{query}' en DuckDuckGo. "
            "Prueba con términos más específicos o pregúntame que te lo explique."
        )

    return f"Resultados para '{query}':\n\n" + "\n\n".join(results)


def explicar_concepto(concepto: str) -> str:
    """Explica un concepto de forma simple usando Claude Haiku."""
    resp = _client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=500,
        system=(
            "Eres TERO, un asistente que explica conceptos de forma clara y simple. "
            "Responde siempre en el idioma en que te preguntan."
        ),
        messages=[{
            "role": "user",
            "content": (
                f"Explícame '{concepto}' de forma simple y clara, como si el que "
                "escucha no sabe nada del tema. Máximo 3 párrafos cortos. "
                "Si es relevante, incluye un ejemplo cotidiano al final."
            ),
        }],
    )
    return resp.content[0].text if resp.content else "No pude generar la explicación."


def hacer_quiz(tema: str) -> str:
    """Genera 3 preguntas de opción múltiple sobre el tema usando Claude Haiku."""
    resp = _client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=700,
        system=(
            "Eres TERO, un asistente educativo. "
            "Responde siempre en el idioma en que te preguntan."
        ),
        messages=[{
            "role": "user",
            "content": (
                f"Genera exactamente 3 preguntas de opción múltiple sobre '{tema}'. "
                "Usa este formato sin excepción:\n\n"
                "1. [pregunta]\n"
                "   A) ...\n"
                "   B) ...\n"
                "   C) ...\n"
                "   D) ...\n"
                "   ✓ Respuesta: [letra]) ...\n\n"
                "Varía la dificultad: una fácil, una media, una difícil."
            ),
        }],
    )
    if not resp.content:
        return "No pude generar el quiz."
    return f"Quiz sobre '{tema}':\n\n{resp.content[0].text}"
