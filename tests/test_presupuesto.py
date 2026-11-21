"""La regla 6 del curso como prueba: el nivel de entrega cumple el presupuesto o falla.

Lee resultados/nivel<N>.json, que genera `python -m agente.evaluar --nivel N`.
"""

import json
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[1]
PRESUPUESTO = yaml.safe_load((RAIZ / "presupuesto.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def resumen():
    ruta = RAIZ / "resultados" / f"nivel{PRESUPUESTO['nivel_entrega']}.json"
    if not ruta.exists():
        pytest.skip(f"Sin resultados: ejecuta python -m agente.evaluar --nivel {PRESUPUESTO['nivel_entrega']}")
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    if not datos["n"]:
        pytest.skip("Los resultados no tienen casos con entrada")
    return datos


def test_precision(resumen):
    if resumen["precision"] is None:
        pytest.skip("Todos los casos los califica un juez")
    assert resumen["precision"] >= PRESUPUESTO["precision_min"]


def test_costo_por_tarea(resumen):
    assert resumen["costo_medio_por_tarea_usd"] <= PRESUPUESTO["costo_max_usd_por_tarea"]


def test_tiempo_de_respuesta(resumen):
    assert resumen["tiempo_max_s"] <= PRESUPUESTO["tiempo_max_s"]
