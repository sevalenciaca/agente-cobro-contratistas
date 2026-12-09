"""Reparte los temas dictados entre las obligaciones específicas de la orden.

Nivel 0: palabras clave, sin modelo. Es la línea base contra la que se mide el nodo LLM
(redactar_actividades), que además redacta cada tema como actividad ejecutada.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Familias de palabras: si el tema y la obligación comparten una familia, el tema va a esa obligación.
FAMILIAS = {
    "evaluar": ["examen", "parcial", "quiz", "nota", "calificac", "evaluac", "evalu"],
    # «asesoria», no «asesor»: las obligaciones de dictar clases suelen nombrar al «Comité Asesor».
    "atender": ["consulta", "atenc", "atend", "asesoria", "tutoria", "dudas"],
}
PENDIENTE = "Sin actividades reportadas para esta obligación en el periodo (por revisar)."


def _normal(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _familias(texto: str) -> set[str]:
    t = _normal(texto)
    return {f for f, raices in FAMILIAS.items() if any(r in t for r in raices)}


@dataclass
class Asignacion:
    por_obligacion: list[list[str]]          # actividades de cada obligación, en orden
    indice_de_tema: list[int] = field(default_factory=list)  # obligación (1..n) de cada tema
    fuente: str = "reglas"


def asignar(obligaciones: list[str], temas: list[str]) -> Asignacion:
    fam_obl = [_familias(o) for o in obligaciones]
    # La obligación «por defecto» es la de dictar las clases; si no hay, la primera.
    defecto = next((i for i, o in enumerate(obligaciones) if re.search(r"dictar|clases|ense", _normal(o))), 0)
    por_obligacion: list[list[str]] = [[] for _ in obligaciones]
    indices = []
    for tema in temas:
        fam = _familias(tema)
        destino = next((i for i, f in enumerate(fam_obl) if f & fam), defecto)
        por_obligacion[destino].append(tema.strip().rstrip("."))
        indices.append(destino + 1)
    por_obligacion = [acts or [PENDIENTE] for acts in por_obligacion]
    return Asignacion(por_obligacion, indices)
