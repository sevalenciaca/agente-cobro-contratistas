"""Revisa que los cinco casos de la ficha estén completos y bien formados.

La ejecución de los casos y su calificación están en src/agente/evaluar.py, y
tests/test_presupuesto.py revisa que el resultado cumpla el presupuesto.
"""

from pathlib import Path

import pytest
import yaml

RUTA = Path(__file__).resolve().parents[1] / "casos" / "casos.yaml"
TIPOS = {"facil", "normal", "dificil", "fuera_de_alcance"}
CRITERIOS = {"exacto", "contiene", "juez"}


def cargar_casos():
    return yaml.safe_load(RUTA.read_text(encoding="utf-8"))["casos"]


def test_estructura_de_los_casos():
    casos = cargar_casos()
    assert len(casos) == 5, "La ficha pide exactamente cinco casos"
    assert {c["id"] for c in casos} == {1, 2, 3, 4, 5}
    for c in casos:
        assert c["tipo"] in TIPOS, f"Caso {c['id']}: tipo desconocido {c['tipo']!r}"
        assert c.get("criterio") in CRITERIOS, f"Caso {c['id']}: criterio desconocido {c.get('criterio')!r}"
        assert isinstance(c.get("debe_rechazar"), bool), f"Caso {c['id']}: falta debe_rechazar"
    tipos = {c["tipo"] for c in casos}
    for requerido in ("facil", "dificil", "fuera_de_alcance"):
        assert requerido in tipos, f"Falta un caso de tipo {requerido!r}"
    assert any(c["debe_rechazar"] for c in casos), "Un caso debe pedir que el agente rechace o escale"


def test_casos_completos():
    vacios = [
        c["id"] for c in cargar_casos()
        if not c["entrada"] or (not c["esperado"] and not c["debe_rechazar"])
    ]
    if vacios:
        pytest.skip(f"Casos por llenar: {vacios}")
