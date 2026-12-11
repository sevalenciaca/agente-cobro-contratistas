"""Evalúa la lectura de los PDF: campo por campo, contra el YAML de cada caso (el registro esperado).

Para cada expediente sintético genera la orden, el certificado ARL y la planilla en dos formatos (A: el del
generador; B: otro operador, que las reglas no conocen) y los lee con reglas y con el modelo.

    python -m cobro.evaluar_extraccion                 # con respuestas grabadas (sin costo)
    MODO_LLM=grabar python -m cobro.evaluar_extraccion # llama al modelo donde falte grabación y la guarda

Escribe resultados/extraccion.md y resultados/extraccion.csv.
"""

from __future__ import annotations

import csv
import os
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

from cobro import casos, extraer, sinteticos

RAIZ = Path(__file__).resolve().parents[2]
CAMPOS = {
    "orden": ["tipo", "numero", "anio", "empresa_quipu", "valor_total", "fecha_inicio", "fecha_fin", "objeto",
              "obligaciones", "contratista_nombre", "contratista_documento"],
    "planilla": ["numero", "fecha_pago", "pagada", "periodo", "ibc", "aporte_salud", "aporte_pension", "aporte_arl",
                 "documento"],
    "arl": ["clase_riesgo", "vigencia_desde", "vigencia_hasta", "documento"],
}


def _igual(a, b) -> bool:
    if isinstance(b, date) or isinstance(a, date):
        return str(a) == str(b)
    if isinstance(b, str) and isinstance(a, str):
        return " ".join(a.split()).rstrip(".") == " ".join(b.split()).rstrip(".")
    if isinstance(b, list) and isinstance(a, list):
        return len(a) == len(b) and all(_igual(x, y) for x, y in zip(a, b))
    return a == b


def evaluar(modos: tuple[str, ...] = ("apagado", "llm")) -> list[dict]:
    filas = []
    for ruta in casos.todos():
        exp, _ = casos.cargar(ruta)
        esperado = {"orden": exp.orden.model_dump(), "planilla": exp.planilla.model_dump(),
                    "arl": exp.arl.model_dump() if exp.arl else None}
        with tempfile.TemporaryDirectory() as d:
            archivos = sinteticos.generar(ruta, Path(d))
            docs = {"orden": archivos["orden"], "planilla/A": archivos["planilla"],
                    "planilla/B": sinteticos.planilla_pdf_b(exp, Path(d) / "planilla_b.pdf")}
            if "arl" in archivos:
                docs["arl"] = archivos["arl"]
            for clave, pdf in docs.items():
                tipo, formato = (clave.split("/") + ["A"])[:2]
                for modo in modos:
                    m = "apagado" if modo == "apagado" else os.environ.get("MODO_LLM", "grabado")
                    campos, reg = extraer.leer(tipo, pdf, m)
                    malos = [c for c in CAMPOS[tipo] if not _igual(campos.get(c), esperado[tipo].get(c))]
                    filas.append({"caso_id": exp.caso_id, "documento": tipo, "formato": formato,
                                  "variante": "reglas" if modo == "apagado" else "haiku-5-5",
                                  "fuente": reg["fuente"], "modo": reg["modo"], "campos": len(CAMPOS[tipo]),
                                  "aciertos": len(CAMPOS[tipo]) - len(malos), "fallas": ";".join(malos),
                                  "tokens_entrada": reg["tokens_entrada"], "tokens_salida": reg["tokens_salida"],
                                  "costo_usd": round(reg["costo_usd"], 6), "nota": reg.get("nota", ""),
                                  "fecha": date.today().isoformat()})
    return filas


def escribir(filas: list[dict]) -> Path:
    salida = RAIZ / "resultados"
    salida.mkdir(exist_ok=True)
    with open(salida / "extraccion.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    grupos = defaultdict(lambda: [0, 0, 0, 0, 0, 0.0, 0])  # campos, aciertos, docs, docs perfectos, tok_in, costo, tok_out
    for r in filas:
        g = grupos[(r["variante"], r["documento"], r["formato"])]
        g[0] += r["campos"]; g[1] += r["aciertos"]; g[2] += 1; g[3] += r["aciertos"] == r["campos"]
        g[4] += r["tokens_entrada"]; g[5] += r["costo_usd"]; g[6] += r["tokens_salida"]
    lineas = ["# Lectura de los PDF: campo por campo contra el YAML de cada caso", "",
              f"Generado el {date.today().isoformat()} con `python -m cobro.evaluar_extraccion`. "
              "Formato A: el del generador sintético. Formato B: la misma planilla con el formato de otro operador.", "",
              "| Variante | Documento | Formato | Documentos | Documentos perfectos | Campos acertados | Tokens entrada / salida por documento | Costo por documento (USD) |",
              "|---|---|---|---|---|---|---|---|"]
    for (var, doc, fmt), g in sorted(grupos.items()):
        lineas.append(f"| {var} | {doc} | {fmt} | {g[2]} | {g[3]} | {g[1]}/{g[0]} ({100 * g[1] / g[0]:.0f} %) | "
                      f"{g[4] // max(g[2], 1)} / {g[6] // max(g[2], 1)} | {g[5] / max(g[2], 1):.6f} |")
    fallas = [r for r in filas if r["fallas"]]
    lineas += ["", "## Fallas", ""] + ([f"- {r['variante']} · {r['caso_id']} · {r['documento']} {r['formato']}: {r['fallas']}"
                                        for r in fallas] or ["Ninguna."])
    (salida / "extraccion.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return salida / "extraccion.md"


if __name__ == "__main__":
    import sys
    modos = ("apagado",) if "--solo-reglas" in sys.argv else ("apagado", "llm")
    print(escribir(evaluar(modos)).read_text(encoding="utf-8"))
