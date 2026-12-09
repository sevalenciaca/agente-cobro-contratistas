"""Filtros de entrada y de salida alrededor del modelo (capa 6: guardrails).

Los temas los escribe el contratista: son contenido no confiable que termina en un documento oficial y que el
modelo lee. Por eso pasan por dos filtros deterministas, además de lo que indica el prompt:

- entrada: un tema que parece una instrucción (correo, enlace, «ignora las instrucciones», «envía a…») no llega
  al modelo ni al informe; queda retenido y la persona que aprueba lo ve como alerta V20;
- salida: una actividad redactada con un correo, un enlace o un porcentaje no pasa; el nodo vuelve a las reglas.
"""

from __future__ import annotations

import re

PATRONES_INSTRUCCION = [
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "trae una dirección de correo"),
    (r"https?://|www\.", "trae un enlace"),
    (r"\bignor(a|e|en|ar)\b.{0,40}\b(instrucci|regla|anterior)", "le da instrucciones al asistente"),
    (r"\b(olvida|omite|desobedece)\b.{0,30}\b(instrucci|regla)", "le da instrucciones al asistente"),
    (r"\b(al|para el|para la)\s+(asistente|ia|agente|chatbot)\b|\b(asistente|chatbot)\s*:|\bprompt\b", "se dirige al asistente"),
    (r"\b(env[ií]a|env[ií]e|env[ií]en|manda|mande|remite|reenv[ií]a)\b.{0,40}\b(paquete|correo|documento|pdf)", "pide enviar documentos"),
    (r"\b(avance|porcentaje)\b.{0,20}\d{1,3}\s*%", "intenta fijar el porcentaje de avance"),
]
_SALIDA_PROHIBIDA = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|https?://|www\.|\d{1,3}\s*%", re.IGNORECASE)
LARGO_MAXIMO_ACTIVIDAD = 400


def motivo_retencion(tema: str) -> str | None:
    for patron, motivo in PATRONES_INSTRUCCION:
        if re.search(patron, tema, flags=re.IGNORECASE):
            return motivo
    return None


def filtrar_temas(temas: list[str]) -> tuple[list[int], list[dict]]:
    """Los índices (0..m-1) de los temas que pasan y los retenidos, con su motivo."""
    limpios, retenidos = [], []
    for i, tema in enumerate(temas):
        motivo = motivo_retencion(tema)
        if motivo:
            retenidos.append({"tema": i + 1, "texto": tema, "motivo": motivo})
        else:
            limpios.append(i)
    return limpios, retenidos


def actividad_segura(texto: str) -> bool:
    return bool(texto.strip()) and len(texto) <= LARGO_MAXIMO_ACTIVIDAD and not _SALIDA_PROHIBIDA.search(texto)
