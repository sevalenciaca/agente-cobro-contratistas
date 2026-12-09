"""Llena la constancia de cumplimiento contractual (U.FT.12.010.053 v4.0).

La firma la supervisora; el agente deja el documento listo para su revisión y firma.
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from cobro.formatos import word
from cobro.modelos import Expediente
from cobro.reglas import Calculo

PLANTILLA = Path(__file__).resolve().parents[3] / "plantillas" / "constancia_U.FT.12.010.053_v4.docx"
W14 = word.W14


class ConstanciaError(ValueError):
    pass


def _modalidad(dropdown_sdt, tipo: str) -> str:
    """El texto de la lista desplegable que corresponde al código de la orden (OSE, OPS, ...)."""
    items = [li.get(qn("w:displayText")) for li in dropdown_sdt.iter(qn("w:listItem"))]
    for item in items:
        if item and re.match(rf"^{tipo}\s*-", item):
            return item.strip()
    raise ConstanciaError(f"la constancia no tiene la modalidad {tipo}")


def _parrafo_que_empieza(doc, inicio: str):
    for p in doc.element.body.iter(qn("w:p")):
        if word.texto(p).strip().startswith(inicio):
            return p
    raise ConstanciaError(f"no se encontró el párrafo «{inicio}»")


def llenar(exp: Expediente, calc: Calculo, destino: Path) -> Path:
    dep = word.dependencia()
    doc = Document(str(PLANTILLA))
    body = doc.element.body
    o, pl = exp.orden, exp.planilla

    for p in body.iter(qn("w:p")):
        word.reemplazar_en_parrafo(p, "[SEDE]", dep["sede"])
        word.reemplazar_en_parrafo(p, "[NOMBRE DE LA DEPENDENCIA]", dep["dependencia"])
        word.reemplazar_en_parrafo(p, "[FIRMA]", "")
        word.reemplazar_en_parrafo(p, "[NOMBRE INTERVENTOR O SUPERVISOR]", dep["supervisor"]["nombre"])
        word.reemplazar_en_parrafo(p, "[No. Identificación]", dep["supervisor"]["documento"])

    # 1. Modalidad (lista desplegable), número/año, QUIPU, contratista e identificación.
    sdts = list(body.iter(qn("w:sdt")))
    lista = next(s for s in sdts if s.find(qn("w:sdtPr")).find(qn("w:dropDownList")) is not None)
    word.poner_texto_control(lista, _modalidad(lista, o.tipo))
    tabla = doc.tables[0]
    word.poner_en_celda(word.celdas(tabla.rows[1])[2], f"{o.numero}/{o.anio}")
    quipu = f"{o.codigo_sgf} - {o.empresa_quipu}" if o.codigo_sgf else str(o.empresa_quipu)
    word.poner_en_celda(word.celdas(tabla.rows[2])[1], quipu)
    word.poner_en_celda(word.celdas(tabla.rows[3])[1], o.contratista_nombre)
    word.poner_en_celda(word.celdas(tabla.rows[4])[1], o.numero_documento)

    # 2. Planilla: número, fecha de pago y periodo.
    p2 = _parrafo_que_empieza(doc, "2.")
    word.llenar_guiones(p2, [pl.numero, pl.fecha_pago.strftime("%d/%m/%Y"), word.periodo_largo(pl.periodo)])

    # 4. Tipo de pago, 5. satisfacción y 6. informe: casillas.
    pago = calc.pago
    etiqueta_pago = {"parcial": "Parcial", "final": "Final", "unico": "Único"}[pago.clase]
    etiquetas = {etiqueta_pago, dep.get("satisfaccion", "Excelente"), calc.informe}
    for sdt in sdts:
        if sdt.find(qn("w:sdtPr")).find(f"{{{W14}}}checkbox") is None:
            continue
        p = sdt.getparent()
        rotulo = word.texto(p).replace("☐", "").strip()
        if any(rotulo.startswith(e) for e in etiquetas):
            word.marcar_casilla(sdt)
            if rotulo.startswith(etiqueta_pago):
                valores = [f" {pago.numero}", word.pesos(pago.valor)] if pago.clase == "parcial" else [word.pesos(pago.valor)]
                word.llenar_guiones(p, valores)

    # Ciudad y fecha de expedición (control de fecha).
    p_final = _parrafo_que_empieza(doc, "Se expide la presente constancia")
    word.llenar_guiones(p_final, [dep["ciudad"]])
    fecha = next(s for s in sdts if s.find(qn("w:sdtPr")).find(qn("w:date")) is not None)
    fecha.find(qn("w:sdtPr")).find(qn("w:date")).set(qn("w:fullDate"), f"{calc.fecha.isoformat()}T00:00:00Z")
    word.poner_texto_control(fecha, word.fecha_larga(calc.fecha))

    # Contacto de la supervisora.
    for p in body.iter(qn("w:p")):
        t = word.texto(p).strip()
        if t.startswith(("Correo electrónico", "Teléfono")):
            word.sin_resaltado(p)
        if t.startswith("Correo electrónico"):
            word.poner_texto_run(p.findall(qn("w:r"))[-1], f": {dep['supervisor']['correo']}")
        elif t.startswith("Teléfono"):
            word.poner_texto_run(p.findall(qn("w:r"))[-1], f"Teléfono: {dep['supervisor']['telefono']}")

    word.metadatos(doc)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(destino))
    return destino
