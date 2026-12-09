"""Llena el informe de ejecución de actividades (U.FT.12.011.020).

Lo firman el contratista y la supervisora (Vo.Bo.). El objeto y las obligaciones salen de la orden; las
actividades ejecutadas, de los temas dictados repartidos por obligación (actividades.py o el nodo LLM).
"""

from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from cobro.actividades import Asignacion
from cobro.formatos import word
from cobro.modelos import Expediente
from cobro.reglas import Calculo

PLANTILLA = Path(__file__).resolve().parents[3] / "plantillas" / "informe_U.FT.12.011.020.docx"


def periodo_informe(exp: Expediente) -> tuple[date, date]:
    """Confirmado: el informe cubre todo el contrato (solo se manda con el pago final o único)."""
    return exp.orden.fecha_inicio, exp.orden.fecha_fin


def _dma(tcs, inicio: int, d: date) -> None:
    for tc, valor in zip(tcs[inicio:inicio + 3], (f"{d.day:02d}", f"{d.month:02d}", str(d.year))):
        word.poner_en_celda(tc, valor)


def llenar(exp: Expediente, calc: Calculo, asignacion: Asignacion, destino: Path) -> Path:
    dep = word.dependencia()
    doc = Document(str(PLANTILLA))
    o = exp.orden
    desde, hasta = periodo_informe(exp)

    # Encabezado: orden, año, contratista, documento y periodo del informe.
    enc = doc.sections[0].header.tables[0]
    word.poner_en_celda(word.celdas(enc.rows[0])[1], str(o.numero))
    word.poner_en_celda(word.celdas(enc.rows[0])[3], str(o.anio))
    word.poner_en_celda(word.celdas(enc.rows[1])[1], o.contratista_nombre)
    word.poner_en_celda(word.celdas(enc.rows[1])[3], o.numero_documento)
    _dma(word.celdas(enc.rows[2]), 2, desde)
    _dma(word.celdas(enc.rows[2]), 6, hasta)

    # Información general: objeto y plazo.
    general = doc.tables[0]
    word.poner_en_celda(word.celdas(general.rows[0])[0], o.objeto, agregar=True)
    _dma(word.celdas(general.rows[1]), 2, o.fecha_inicio)
    _dma(word.celdas(general.rows[1]), 6, o.fecha_fin)

    # Detalle de la ejecución: una fila por obligación.
    detalle = doc.tables[1]
    plantilla_fila = detalle.rows[2]._tr
    for fila in detalle.rows[3:]:
        detalle._tbl.remove(fila._tr)
    periodo_pct, acumulado_pct = calc.avance
    anterior = plantilla_fila
    for i, (obligacion, actividades) in enumerate(zip(o.obligaciones, asignacion.por_obligacion), start=1):
        tr = plantilla_fila if i == 1 else copy.deepcopy(plantilla_fila)
        if i > 1:
            anterior.addnext(tr)
        anterior = tr
        tcs = tr.findall(qn("w:tc"))
        word.poner_en_celda(tcs[0], str(i))
        word.poner_en_celda(tcs[1], obligacion)
        word.varios_parrafos(tcs[2], [f"• {a}" for a in actividades])
        word.alinear_izquierda(tcs[1])
        word.alinear_izquierda(tcs[2])
        word.poner_en_celda(tcs[3], f"{periodo_pct} %")
        word.poner_en_celda(tcs[4], f"{acumulado_pct} %")

    # Fecha de la firma: «se firma el presente informe el día de mes de año».
    for p in doc.element.body.iter(qn("w:p")):
        if word.texto(p).startswith("En constancia de lo anterior"):
            reemplazos = {"día": str(calc.fecha.day), "mes": word.MESES[calc.fecha.month - 1], "año": str(calc.fecha.year)}
            for r in p.findall(qn("w:r")):
                t = word.texto(r)
                if t in reemplazos:
                    word.poner_texto_run(r, reemplazos.pop(t))

    # Firmas: nombres del contratista y de la supervisora.
    firmas = doc.tables[3]
    for tc in firmas._tbl.iter(qn("w:tc")):
        for p in tc.findall(qn("w:p")):
            t = word.texto(p).strip()
            if t == "Nombre:":
                fila = tc.getparent()
                es_contratista = fila is firmas.rows[0]._tr and tc is word.celdas(firmas.rows[0])[0]
                nombre = o.contratista_nombre if es_contratista else dep["supervisor"]["nombre"]
                word.poner_texto_run(p.findall(qn("w:r"))[-1], f"Nombre: {nombre}")

    word.metadatos(doc)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(destino))
    return destino
