"""Genera los documentos de entrada de un expediente sintético: orden, planilla y certificado ARL en PDF.

Cada PDF lleva una marca de agua y un pie que dicen que es un documento sintético de prueba, sin
validez. Los datos salen del YAML del caso, que es a la vez el registro esperado de la extracción.

    python -m cobro.sinteticos            # todos los casos → datos/generados/<caso>/
"""

from __future__ import annotations

import argparse
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from cobro import casos
from cobro.formatos.word import fecha_larga, periodo_largo, pesos
from cobro.modelos import Expediente

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "datos" / "generados"
AVISO = "DOCUMENTO SINTÉTICO · SOLO PARA PRUEBAS DEL CURSO · SIN VALIDEZ"

_base = getSampleStyleSheet()
TITULO = ParagraphStyle("t", parent=_base["Title"], fontSize=13, leading=16)
NORMAL = ParagraphStyle("n", parent=_base["Normal"], fontSize=9.5, leading=13)
PEQ = ParagraphStyle("p", parent=_base["Normal"], fontSize=8, leading=10)


def _marca(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica-Bold", 34)
    canvas.setFillGray(0.88)
    canvas.translate(letter[0] / 2, letter[1] / 2)
    canvas.rotate(35)
    canvas.drawCentredString(0, 0, "SINTÉTICO · SIN VALIDEZ")
    canvas.restoreState()
    canvas.setFont("Helvetica", 7)
    canvas.drawCentredString(letter[0] / 2, 1.2 * cm, AVISO)


def _pdf(destino: Path, elementos: list) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(destino), pagesize=letter, topMargin=2 * cm, bottomMargin=2 * cm,
                      title=destino.stem, author="Generador sintético del curso").build(
        elementos, onFirstPage=_marca, onLaterPages=_marca)
    return destino


def _tabla(filas, anchos):
    t = Table(filas, colWidths=anchos)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, "#555555"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                           ("BACKGROUND", (0, 0), (-1, 0), "#DDDDDD"), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def orden_pdf(exp: Expediente, destino: Path) -> Path:
    o = exp.orden
    nombres = {"OSE": "ORDEN CONTRACTUAL DE SERVICIOS", "OPS": "ORDEN CONTRACTUAL DE PRESTACIÓN DE SERVICIOS"}
    el = [
        Paragraph(f"{nombres.get(o.tipo, 'ORDEN CONTRACTUAL')} {o.tipo} No. {o.numero} DE {o.anio}", TITULO),
        Paragraph(f"Código de la empresa en QUIPU: <b>{o.empresa_quipu}</b>", NORMAL), Spacer(1, 6),
        Paragraph(f"<b>CONTRATISTA:</b> {o.contratista_nombre}", NORMAL),
        Paragraph(f"<b>IDENTIFICACIÓN:</b> {o.contratista_documento}", NORMAL), Spacer(1, 6),
        Paragraph(f"<b>OBJETO:</b> {o.objeto}", NORMAL), Spacer(1, 6),
        Paragraph(f"<b>VALOR:</b> ${pesos(o.valor_total)} M/CTE, incluidos todos los impuestos a que haya lugar.", NORMAL),
        Paragraph(f"<b>PLAZO:</b> desde el {fecha_larga(o.fecha_inicio)} hasta el {fecha_larga(o.fecha_fin)}.", NORMAL),
        Paragraph("<b>FORMA DE PAGO:</b> pagos mensuales vencidos, proporcionales al servicio prestado, previa "
                  "presentación del informe de ejecución de actividades, la planilla de aportes al Sistema de Seguridad "
                  "Social Integral del periodo y la constancia de cumplimiento expedida por la supervisión.", NORMAL),
        Spacer(1, 6), Paragraph("<b>OBLIGACIONES ESPECÍFICAS DEL CONTRATISTA:</b>", NORMAL),
    ]
    el += [Paragraph(f"{i}. {ob}", NORMAL) for i, ob in enumerate(o.obligaciones, 1)]
    el += [Spacer(1, 6), Paragraph("<b>SUPERVISIÓN:</b> la ejercerá quien dirija el área curricular, o quien haga sus veces.", NORMAL)]
    return _pdf(destino, el)


def planilla_pdf(exp: Expediente, destino: Path) -> Path:
    p = exp.planilla
    periodo = f"{p.periodo[3:]}-{p.periodo[:2]}"
    estado = "PAGADA" if p.pagada else "PENDIENTE DE PAGO"
    el = [
        Paragraph("COMPROBANTE DE PAGO · PLANILLA INTEGRADA DE LIQUIDACIÓN DE APORTES (PILA)", TITULO),
        Paragraph(f"Operador: {p.operador or 'OPERADOR PILA SINTÉTICO'}", NORMAL), Spacer(1, 6),
        _tabla([["Número de planilla", "Tipo de planilla", "Fecha de pago", "Estado"],
                [p.numero, "I - Independiente", p.fecha_pago.strftime("%d/%m/%Y"), estado]], [4.5 * cm] * 4),
        Spacer(1, 8),
        _tabla([["Aportante / cotizante", "Documento", "Periodo pensión", "Periodo salud"],
                [exp.orden.contratista_nombre, p.documento, periodo, periodo]], [6 * cm, 4 * cm, 4 * cm, 4 * cm]),
        Spacer(1, 8),
        _tabla([["Subsistema", "IBC", "Valor pagado"],
                ["Salud", f"${pesos(p.ibc)}", f"${pesos(p.aporte_salud)}"],
                ["Pensión", f"${pesos(p.ibc)}", f"${pesos(p.aporte_pension)}"],
                ["Riesgos laborales", f"${pesos(p.ibc) if p.aporte_arl else '0'}", f"${pesos(p.aporte_arl)}"],
                ["TOTAL", "", f"${pesos(p.aporte_salud + p.aporte_pension + p.aporte_arl)}"]],
               [6 * cm, 5 * cm, 5 * cm]),
        Spacer(1, 10),
        Paragraph(f"Periodo de cotización: {periodo_largo(p.periodo)}.", PEQ),
    ]
    return _pdf(destino, el)


def planilla_pdf_b(exp: Expediente, destino: Path) -> Path:
    """La misma planilla con el formato de otro operador: texto corrido, otras etiquetas, otro orden.

    Sirve para medir si la lectura aguanta un formato que no conoce (las reglas no; el modelo sí).
    """
    p = exp.planilla
    estado = "fue pagada" if p.pagada else "NO registra pago"
    el = [
        Paragraph("Aportes en Línea Sintético · Certificado de pago de aportes a seguridad social", TITULO),
        Paragraph(f"La planilla No. <b>{p.numero}</b> {estado} el {fecha_larga(p.fecha_pago)}.", NORMAL), Spacer(1, 6),
        Paragraph(f"Cotizante: {exp.orden.contratista_nombre} ({p.documento}), independiente.", NORMAL),
        Paragraph(f"Mes cotizado (salud y pensión): {periodo_largo(p.periodo)}.", NORMAL), Spacer(1, 8),
        _tabla([["Concepto", "Valor"],
                ["Ingreso base de cotización", f"{pesos(p.ibc)} pesos"],
                ["Aporte EPS (salud)", f"{pesos(p.aporte_salud)} pesos"],
                ["Aporte AFP (pensión)", f"{pesos(p.aporte_pension)} pesos"],
                ["Aporte ARL", f"{pesos(p.aporte_arl)} pesos"]], [9 * cm, 6 * cm]),
        Spacer(1, 10), Paragraph(f"Operador de información: {p.operador or 'OPERADOR PILA SINTÉTICO'}.", PEQ),
    ]
    return _pdf(destino, el)


def arl_pdf(exp: Expediente, destino: Path) -> Path:
    a = exp.arl
    romanos = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V"}
    el = [
        Paragraph("CERTIFICADO DE AFILIACIÓN AL SISTEMA GENERAL DE RIESGOS LABORALES", TITULO),
        Paragraph("ARL SINTÉTICA S.A. certifica que:", NORMAL), Spacer(1, 6),
        Paragraph(f"<b>{exp.orden.contratista_nombre}</b>, identificado(a) con {a.documento}, se encuentra afiliado(a) "
                  "como trabajador(a) independiente con contrato de prestación de servicios.", NORMAL), Spacer(1, 6),
        _tabla([["Contratante", "Clase de riesgo", "Vigencia desde", "Vigencia hasta", "Estado"],
                ["UNIVERSIDAD NACIONAL DE COLOMBIA", f"{a.clase_riesgo} ({romanos[a.clase_riesgo]})",
                 a.vigencia_desde.strftime("%d/%m/%Y"), a.vigencia_hasta.strftime("%d/%m/%Y"), "ACTIVA"]],
               [6 * cm, 2.8 * cm, 2.8 * cm, 2.8 * cm, 2.2 * cm]),
        Spacer(1, 8), Paragraph("Se expide a solicitud del interesado.", NORMAL),
    ]
    return _pdf(destino, el)


def generar(ruta_caso: Path, carpeta: Path = SALIDA) -> dict[str, Path]:
    exp, _ = casos.cargar(ruta_caso)
    dest = carpeta / exp.caso_id
    archivos = {"orden": orden_pdf(exp, dest / "orden.pdf"), "planilla": planilla_pdf(exp, dest / "planilla.pdf")}
    if exp.arl:
        archivos["arl"] = arl_pdf(exp, dest / "certificado_arl.pdf")
    temas = dest / "temas.txt"
    temas.write_text("\n".join(exp.cobro.temas) + "\n", encoding="utf-8")
    archivos["temas"] = temas
    return archivos


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("casos", nargs="*", type=Path)
    rutas = [r if r.suffix else casos.CARPETA / f"{r}.yaml" for r in a.parse_args().casos] or casos.todos()
    for r in rutas:
        archivos = generar(r)
        print(r.stem, "→", ", ".join(p.name for p in archivos.values()))


if __name__ == "__main__":
    main()
