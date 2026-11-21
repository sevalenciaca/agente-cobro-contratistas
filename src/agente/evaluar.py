"""Banco de pruebas: ejecuta los casos con un nivel de la pila y mide cada uno.

Por caso registra si acertó, los tokens, el costo y el tiempo. El resumen trae la
métrica del proyecto: el costo por tarea acertada.

    python -m agente.evaluar --nivel 0
    python -m agente.evaluar --nivel 0 --casos casos/desarrollo.yaml

Para un nivel nuevo, agreguen su módulo a NIVELES con una función resolver(entrada).
"""

import argparse
import importlib
import json
import time
from pathlib import Path

import yaml

from agente.precios import costo_usd

RAIZ = Path(__file__).resolve().parents[2]
NIVELES = {
    0: "agente.nivel0_reglas",
    # 1: "agente.nivel1_llm",   # sesiones 2 y 3: LLM directo con salida estructurada
}


def activar_cache_de_respuestas(ruta: Path) -> bool:
    """Guarda en disco las respuestas del modelo: repetir una llamada idéntica no gasta tokens."""
    try:
        from langchain_community.cache import SQLiteCache
        from langchain_core.globals import set_llm_cache
    except ImportError:
        return False
    ruta.parent.mkdir(parents=True, exist_ok=True)
    set_llm_cache(SQLiteCache(database_path=str(ruta)))
    return True


def normalizar(texto: str) -> str:
    return " ".join(str(texto).lower().split())


def calificar(caso: dict, r) -> bool | None:
    """True o False según el criterio del caso; None si lo califica un juez."""
    if caso.get("debe_rechazar"):
        return r.rechazado
    if r.rechazado or not r.resuelto:
        return False
    criterio = caso.get("criterio", "exacto")
    if criterio == "exacto":
        return normalizar(r.salida) == normalizar(caso["esperado"])
    if criterio == "contiene":
        return normalizar(caso["esperado"]) in normalizar(r.salida)
    if criterio == "juez":
        return None
    raise ValueError(f"Caso {caso['id']}: criterio desconocido {criterio!r}")


def evaluar(nivel: int, ruta_casos: Path, batch: bool = False) -> dict:
    resolver = importlib.import_module(NIVELES[nivel]).resolver
    casos = yaml.safe_load(ruta_casos.read_text(encoding="utf-8"))["casos"] or []
    casos = [c for c in casos if c.get("entrada")]
    filas = []
    for caso in casos:
        inicio = time.perf_counter()
        r = resolver(caso["entrada"])
        tiempo = time.perf_counter() - inicio
        filas.append({
            "id": caso["id"],
            "tipo": caso.get("tipo"),
            "acierto": calificar(caso, r),
            "resuelto": r.resuelto,
            "salida": r.salida,
            "rechazado": r.rechazado,
            "uso": r.uso or {},
            "costo_usd": costo_usd(r.modelo, r.uso, batch) if r.modelo else 0.0,
            "tiempo_s": round(tiempo, 4),
        })

    calificados = [f for f in filas if f["acierto"] is not None]
    aciertos = sum(1 for f in calificados if f["acierto"])
    costo_total = sum(f["costo_usd"] for f in filas)
    n = len(filas)
    return {
        "nivel": nivel,
        "casos": str(ruta_casos.relative_to(RAIZ) if ruta_casos.is_relative_to(RAIZ) else ruta_casos),
        "n": n,
        "precision": aciertos / len(calificados) if calificados else None,
        "resueltos_en_este_nivel": sum(1 for f in filas if f["resuelto"]) / n if n else None,
        "costo_total_usd": costo_total,
        "costo_medio_por_tarea_usd": costo_total / n if n else None,
        "costo_por_tarea_acertada_usd": costo_total / aciertos if aciertos else None,
        "tiempo_max_s": max((f["tiempo_s"] for f in filas), default=None),
        "pendientes_de_juez": len(filas) - len(calificados),
        "filas": filas,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--nivel", type=int, default=0, choices=sorted(NIVELES))
    p.add_argument("--casos", type=Path, default=RAIZ / "casos" / "casos.yaml")
    p.add_argument("--salida", type=Path, default=RAIZ / "resultados")
    p.add_argument("--batch", action="store_true", help="calcula el costo con el descuento de la Batch API")
    a = p.parse_args()

    activar_cache_de_respuestas(RAIZ / ".cache" / "respuestas.sqlite")
    resumen = evaluar(a.nivel, a.casos.resolve(), a.batch)
    a.salida.mkdir(parents=True, exist_ok=True)
    destino = a.salida / f"nivel{a.nivel}.json"
    destino.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Nivel {a.nivel} · {resumen['n']} casos · precisión {resumen['precision']}")
    print(f"Costo por tarea acertada: {resumen['costo_por_tarea_acertada_usd']} USD")
    print(f"Resultados en {destino}")


if __name__ == "__main__":
    main()
