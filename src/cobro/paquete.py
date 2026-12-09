"""Arma lo que se le envía a la supervisora: dos PDF por cobro.

  1_paquete_...pdf    rentas + certificado ARL (solo si es Riesgo 1) + planilla + informe de ejecución (si aplica)
  2_constancia_...pdf constancia de cumplimiento contractual

Además deja los editables (rentas.xlsx, informe.docx, constancia.docx) y un resumen.json con las decisiones,
los hallazgos y los supuestos. Si la validación encuentra un error, no arma nada: deja un borrador de
devolución para el contratista. Ningún documento se firma ni se envía aquí: eso lo hacen personas.

    python -m cobro.paquete casos/expedientes/C01.yaml
    python -m cobro.paquete --todos
"""

from __future__ import annotations

import argparse
import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from cobro import actividades, casos, pdf, reglas, sinteticos
from cobro.formatos import constancia, informe, rentas
from cobro.modelos import Expediente
from cobro.validar import Hallazgo, ruta, validar

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "salida"


def borrador_devolucion(exp: Expediente, hallazgos: list[Hallazgo]) -> str:
    o, c = exp.orden, exp.cobro
    lineas = [f"- {h.mensaje}" for h in hallazgos if h.severidad == "devolver"]
    return (
        f"Asunto: Cobro {o.tipo} {o.numero} de {o.anio} · periodo {c.periodo} · documentos por corregir\n\n"
        f"Hola, {o.contratista_nombre.title()}:\n\n"
        "Revisamos los documentos de su cobro y antes de enviarlos a firma hay que corregir lo siguiente:\n\n"
        + "\n".join(lineas)
        + "\n\nCuando nos envíe los documentos corregidos, armamos el paquete de nuevo.\n\n"
        "Cordialmente,\nApoyo administrativo del área curricular\n\n"
        "[BORRADOR generado por el agente. Lo revisa y lo envía una persona.]\n"
    )


def _nombre(exp: Expediente) -> str:
    o = exp.orden
    return f"{o.tipo}{o.numero}-{o.anio}_{exp.cobro.periodo[3:]}-{exp.cobro.periodo[:2]}"


def generar_documentos(exp: Expediente, carpeta: Path, archivos: dict[str, Path],
                       asignacion: actividades.Asignacion | None = None) -> dict:
    """Llena los formatos y arma los dos PDF. Supone que la validación ya dio la ruta «paquete»."""
    calc = reglas.calcular(exp)
    asignacion = asignacion or actividades.asignar(exp.orden.obligaciones, exp.cobro.temas)
    nombre = _nombre(exp)
    editables = carpeta / "editables"
    _, rentas_pdf, notas = rentas.generar(exp, calc, editables)
    pdfs = {"rentas": rentas_pdf, "planilla": Path(archivos["planilla"])}
    if "arl" in calc.anexos:
        pdfs["arl"] = Path(archivos["arl"])
    if "informe" in calc.anexos:
        pdfs["informe"] = pdf.a_pdf(informe.llenar(exp, calc, asignacion, editables / "informe.docx"), editables)
    const_pdf = pdf.a_pdf(constancia.llenar(exp, calc, editables / "constancia.docx"), editables)
    paquete = pdf.unir([pdfs[a] for a in calc.anexos], carpeta / f"1_paquete_{nombre}.pdf")
    segunda = carpeta / f"2_constancia_{nombre}.pdf"
    segunda.write_bytes(const_pdf.read_bytes())
    return {
        "pdf_1": paquete.name, "pdf_1_paginas": pdf.paginas(paquete), "pdf_1_contenido": calc.anexos,
        "pdf_2": segunda.name,
        "riesgo": calc.riesgo, "dias": calc.dias, "meses_excel": calc.meses,
        "aportes_esperados": asdict(calc.aportes), "e45": calc.e45.strip(),
        "pago": asdict(calc.pago), "avance": calc.avance, "informe": calc.informe,
        "fecha_documentos": calc.fecha.isoformat(),
        "temas_por_obligacion": asignacion.indice_de_tema, "actividades_fuente": asignacion.fuente,
        "actividades": asignacion.por_obligacion if "informe" in calc.anexos else [],
        "supuestos": calc.supuestos, "notas_doble_calculo": notas,
        "firmas_pendientes": {
            "rentas": "contratista (no firma si va por la Central de Pagos)",
            "informe": "contratista y supervisora (Vo.Bo.)" if "informe" in calc.anexos else "no aplica (pago parcial)",
            "constancia": "supervisora",
        },
    }


def armar(exp: Expediente, carpeta: Path, archivos: dict[str, Path]) -> dict:
    """Flujo sin grafo (nivel 0): validar → documentos o borrador de devolución. Lo usan la CLI y las pruebas."""
    carpeta.mkdir(parents=True, exist_ok=True)
    hallazgos = validar(exp)
    camino = ruta(hallazgos)
    resumen: dict = {"caso_id": exp.caso_id, "ruta": camino, "hallazgos": [h.dict() for h in hallazgos]}
    if camino == "rechazo":
        resumen["respuesta"] = "No se arma el paquete: " + "; ".join(h.mensaje for h in hallazgos if h.severidad == "rechazo")
    elif camino == "devolver":
        borrador = carpeta / "borrador_devolucion.txt"
        borrador.write_text(borrador_devolucion(exp, hallazgos), encoding="utf-8")
        resumen["borrador"] = borrador.name
    else:
        resumen |= generar_documentos(exp, carpeta, archivos)
    (carpeta / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return resumen


def armar_caso(ruta_caso: Path, salida: Path = SALIDA) -> dict:
    exp, _ = casos.cargar(ruta_caso)
    with tempfile.TemporaryDirectory(prefix="entrada-") as tmp:
        archivos = sinteticos.generar(ruta_caso, Path(tmp))
        return armar(exp, salida / exp.caso_id, archivos)


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("casos", nargs="*", type=Path)
    a.add_argument("--todos", action="store_true")
    a.add_argument("--salida", type=Path, default=SALIDA)
    args = a.parse_args()
    rutas = casos.todos() if args.todos or not args.casos else args.casos
    for r in rutas:
        res = armar_caso(r, args.salida)
        detalle = res.get("pdf_1") or res.get("borrador") or res.get("respuesta")
        print(f"{res['caso_id']:4} {res['ruta']:9} {[h['codigo'] for h in res['hallazgos']]} → {detalle}")


if __name__ == "__main__":
    main()
