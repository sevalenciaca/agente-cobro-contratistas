"""Revisa que los cinco casos de la ficha estén completos y bien formados.

Cuando exista el agente (sesión 2 en adelante), agrega aquí una prueba que
ejecute cada caso y compare la salida con "esperado" según el criterio de éxito.
"""

from pathlib import Path

import pytest
import yaml

RUTA = Path(__file__).resolve().parents[1] / "casos" / "casos.yaml"
TIPOS = {"facil", "normal", "dificil", "fuera_de_alcance"}


def cargar_casos():
    return yaml.safe_load(RUTA.read_text(encoding="utf-8"))["casos"]


def test_estructura_de_los_casos():
    casos = cargar_casos()
    assert len(casos) == 5, "La ficha pide exactamente cinco casos"
    assert {c["id"] for c in casos} == {1, 2, 3, 4, 5}
    for c in casos:
        assert c["tipo"] in TIPOS, f"Caso {c['id']}: tipo desconocido {c['tipo']!r}"
    tipos = {c["tipo"] for c in casos}
    for requerido in ("facil", "dificil", "fuera_de_alcance"):
        assert requerido in tipos, f"Falta un caso de tipo {requerido!r}"


def test_casos_completos():
    vacios = [c["id"] for c in cargar_casos() if not c["entrada"] or not c["esperado"]]
    if vacios:
        pytest.skip(f"Casos por llenar: {vacios}")
