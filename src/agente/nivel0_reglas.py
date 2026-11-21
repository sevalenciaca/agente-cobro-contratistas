"""Nivel 0: la línea base determinista, sin LLM y con costo cero.

Antes de pagar tokens, midan cuánto resuelven unas reglas simples. Lo que resuelvan
aquí no sube al modelo (la cascada: reglas, luego Haiku 5.5, luego el agente).
Llenen REGLAS cuando exista la idea del proyecto.
"""

import re

from agente.respuesta import Respuesta

# Cada regla: (patrón de la entrada, salida). La primera que coincide gana.
REGLAS: list[tuple[str, str]] = []

# Patrones de entradas que el agente no debe atender: se rechazan sin llamar al modelo.
FUERA_DE_ALCANCE: list[str] = []


def resolver(entrada: str) -> Respuesta:
    for patron in FUERA_DE_ALCANCE:
        if re.search(patron, entrada, flags=re.IGNORECASE):
            return Respuesta(salida="", rechazado=True)
    for patron, salida in REGLAS:
        if re.search(patron, entrada, flags=re.IGNORECASE):
            return Respuesta(salida=salida)
    # Sin regla que aplique: en la cascada, este caso subiría al nivel 1.
    return Respuesta(salida="", resuelto=False)
