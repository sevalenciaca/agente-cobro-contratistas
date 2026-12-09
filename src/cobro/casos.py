"""Carga los expedientes sintéticos de casos/expedientes/*.yaml."""

from __future__ import annotations

from pathlib import Path

import yaml

from cobro.modelos import Expediente

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "casos" / "expedientes"


def leer_yaml(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def cargar(ruta: Path | str) -> tuple[Expediente, dict]:
    """El expediente y su bloque «esperado»."""
    datos = leer_yaml(Path(ruta))
    esperado = datos.pop("esperado", {})
    for clave in ("tipo", "descripcion"):
        datos.pop(clave, None)
    return Expediente.model_validate(datos), esperado


def todos() -> list[Path]:
    return sorted(CARPETA.glob("*.yaml"))
