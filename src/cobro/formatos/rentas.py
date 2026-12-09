"""Llena el formato oficial de rentas (U.FT.12.010.069 v6) editando el XML del .xlsx.

Por qué no openpyxl: al guardar borra las listas desplegables (extensión x14) y la protección del libro.
Aquí solo se escriben las celdas desbloqueadas de «Certificación Mensual»; el resto del archivo queda
byte a byte igual. Las fórmulas las recalcula Excel al abrir (fullCalcOnLoad) y LibreOffice al exportar.
"""

from __future__ import annotations

import re
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

from lxml import etree

from cobro import reglas
from cobro.modelos import Expediente, periodo_a_fecha
from cobro.reglas import Calculo

PLANTILLA = Path(__file__).resolve().parents[3] / "plantillas" / "rentas_U.FT.12.010.069_v6.xlsx"
HOJA = "Certificación Mensual"
M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PR = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
FILAS_ORDENES = range(23, 28)  # filas 23 a 27: una orden vigente por fila
AUTOR = "Agente de cobro de contratistas"


def serial_excel(d: date) -> int:
    return (d - date(1899, 12, 30)).days


def valores(exp: Expediente, calc: Calculo) -> dict[str, object]:
    """Celda → valor, solo en celdas desbloqueadas (las azules) de «Certificación Mensual»."""
    o = exp.orden
    ordenes = [o, *exp.otras_ordenes]
    if len(ordenes) > len(FILAS_ORDENES):
        raise ValueError("el formato admite como máximo 5 órdenes vigentes")
    v: dict[str, object] = {
        "D17": o.contratista_nombre,
        "D18": o.contratista_documento,
        "D19": calc.correo,
        "I17": calc.fecha,
        "I18": "SI" if exp.cobro.pensionado else "NO",
        "C41": periodo_a_fecha(exp.cobro.periodo),
        "C42": periodo_a_fecha(exp.planilla.periodo),
        "E45": calc.e45,
    }
    for fila, orden in zip(FILAS_ORDENES, ordenes):
        riesgo = reglas.clase_riesgo(orden)
        v |= {
            f"C{fila}": orden.empresa_quipu,
            f"D{fila}": orden.tipo,
            f"E{fila}": orden.numero,
            f"F{fila}": orden.valor_total,
            f"G{fila}": orden.fecha_inicio,
            f"H{fila}": orden.fecha_fin,
            f"I{fila}": f"Riesgo {riesgo}" if riesgo else "",
        }
    return v


def _ruta_hoja(z: zipfile.ZipFile, nombre: str) -> str:
    wb = etree.fromstring(z.read("xl/workbook.xml"))
    rid = next(s.get(f"{{{R}}}id") for s in wb.iter(f"{{{M}}}sheet") if s.get("name") == nombre)
    rels = etree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    destino = next(r.get("Target") for r in rels.iter(f"{{{PR}}}Relationship") if r.get("Id") == rid)
    return "xl/" + destino.lstrip("/").removeprefix("xl/")


def _escribir_celda(hoja: etree._Element, ref: str, valor: object) -> None:
    c = hoja.find(f".//{{{M}}}c[@r='{ref}']")
    if c is None:
        raise KeyError(f"la plantilla no tiene la celda {ref}")
    if c.find(f"{{{M}}}f") is not None:
        raise ValueError(f"{ref} tiene fórmula: no se escribe")
    for hijo in list(c):
        c.remove(hijo)
    c.attrib.pop("t", None)
    if valor is None or valor == "":
        return
    if isinstance(valor, str):
        c.set("t", "inlineStr")
        t = etree.SubElement(etree.SubElement(c, f"{{{M}}}is"), f"{{{M}}}t")
        t.text = valor
        t.set(XML_SPACE, "preserve")
    else:
        etree.SubElement(c, f"{{{M}}}v").text = str(serial_excel(valor) if isinstance(valor, date) else valor)


def _xml(el: etree._Element) -> bytes:
    return etree.tostring(el, xml_declaration=True, encoding="UTF-8", standalone=True)


def llenar(exp: Expediente, calc: Calculo, destino: Path) -> Path:
    """Escribe el .xlsx lleno, sin resultados de fórmulas (Excel los recalcula al abrir)."""
    celdas = valores(exp, calc)
    with zipfile.ZipFile(PLANTILLA) as z:
        ruta_hoja = _ruta_hoja(z, HOJA)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destino, "w") as out:
            for info in z.infolist():
                datos = z.read(info.filename)
                if info.filename == ruta_hoja:
                    hoja = etree.fromstring(datos)
                    for ref, valor in celdas.items():
                        _escribir_celda(hoja, ref, valor)
                    datos = _xml(hoja)
                elif info.filename == "xl/workbook.xml":
                    wb = etree.fromstring(datos)
                    wb.find(f"{{{M}}}calcPr").set("fullCalcOnLoad", "1")
                    datos = _xml(wb)
                elif info.filename == "docProps/core.xml":
                    texto = datos.decode("utf-8")
                    texto = re.sub(r"(<dc:creator>)[^<]*(</dc:creator>)", rf"\g<1>{AUTOR}\g<2>", texto)
                    texto = re.sub(r"(<cp:lastModifiedBy>)[^<]*(</cp:lastModifiedBy>)", rf"\g<1>{AUTOR}\g<2>", texto)
                    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    texto = re.sub(r"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)", rf"\g<1>{ahora}\g<2>", texto)
                    datos = texto.encode("utf-8")
                out.writestr(info, datos)
    return destino


class DobleCalculoError(RuntimeError):
    """Las reglas en Python y el Excel recalculado no dan lo mismo: el formato no se entrega."""


def _resultados_formulas(ruta: Path, hoja: str) -> dict[str, tuple[str | None, str | None]]:
    """Celda con fórmula → (tipo, valor en caché), tal como los dejó LibreOffice al recalcular."""
    with zipfile.ZipFile(ruta) as z:
        sh = etree.fromstring(z.read(_ruta_hoja(z, hoja)))
    out = {}
    for c in sh.iter(f"{{{M}}}c"):
        if c.find(f"{{{M}}}f") is not None:
            v = c.find(f"{{{M}}}v")
            out[c.get("r")] = (c.get("t"), v.text if v is not None else None)
    return out


def _verificar_y_corregir(cache: dict, calc: Calculo) -> list[str]:
    """Compara el recálculo de LibreOffice con las reglas y corrige lo que LibreOffice calcula mal.

    Datos!J16 (ARL) es una fórmula matricial que lee las filas 24-27 aunque estén vacías. En Excel una
    celda vacía vale 0; en LibreOffice, dentro de una matriz, VALUE("") da error y el IFERROR deja la ARL
    en 0. Por eso la ARL y el total se toman de las reglas, que replican la fórmula de Excel.
    """
    a = calc.aportes
    hoja = cache[HOJA]
    for ref, esperado, nombre in [("I36", a.salud, "salud"), ("I37", a.pension, "pensión"), ("I38", a.solidaridad, "solidaridad")]:
        obtenido = float(hoja[ref][1] or 0)
        if abs(obtenido - esperado) > 0.5:
            raise DobleCalculoError(f"{nombre}: el Excel da {obtenido:,.0f} y las reglas {esperado:,}")
    notas = []
    if float(hoja["I39"][1] or 0) != a.arl:
        notas.append(f"ARL tomada de las reglas ({a.arl:,}); LibreOffice daba {float(hoja['I39'][1] or 0):,.0f}")
    hoja["I39"] = ("n", str(a.arl))
    hoja["I40"] = ("n", str(a.total))
    cache["Datos"]["J16"] = ("n", str(a.arl))
    return notas


def _con_resultados(base: Path, destino: Path, cache: dict, para_pdf: bool) -> Path:
    """Copia el .xlsx con los resultados de las fórmulas en caché.

    para_pdf: oculta «Instrucciones» (solo se exporta la hoja del formato) y quita el recálculo al
    abrir, para que LibreOffice muestre exactamente los valores verificados.
    """
    with zipfile.ZipFile(base) as z:
        rutas = {_ruta_hoja(z, h): h for h in cache}
        with zipfile.ZipFile(destino, "w") as out:
            for info in z.infolist():
                datos = z.read(info.filename)
                if info.filename in rutas:
                    sh = etree.fromstring(datos)
                    resultados = cache[rutas[info.filename]]
                    for c in sh.iter(f"{{{M}}}c"):
                        if c.find(f"{{{M}}}f") is None or c.get("r") not in resultados:
                            continue
                        tipo, valor = resultados[c.get("r")]
                        v = c.find(f"{{{M}}}v")
                        if v is None:
                            v = etree.SubElement(c, f"{{{M}}}v")
                        v.text = valor or ""
                        if tipo in ("str", "e", "b"):
                            c.set("t", tipo)
                        else:
                            c.attrib.pop("t", None)
                    datos = _xml(sh)
                elif info.filename == "xl/workbook.xml" and para_pdf:
                    wb = etree.fromstring(datos)
                    wb.find(f"{{{M}}}calcPr").attrib.pop("fullCalcOnLoad", None)
                    for s in wb.iter(f"{{{M}}}sheet"):
                        if s.get("name") == "Instrucciones":
                            s.set("state", "hidden")
                    datos = _xml(wb)
                out.writestr(info, datos)
    return destino


def generar(exp: Expediente, calc: Calculo, carpeta: Path) -> tuple[Path, Path, list[str]]:
    """rentas.xlsx (editable) y rentas.pdf (solo «Certificación Mensual»), con el doble cálculo verificado."""
    import tempfile

    from cobro import pdf

    carpeta.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rentas-") as tmp:
        t = Path(tmp)
        base = llenar(exp, calc, t / "base.xlsx")
        recalculado = pdf.recalcular_xlsx(base, t / "recalculado")
        cache = {HOJA: _resultados_formulas(recalculado, HOJA), "Datos": _resultados_formulas(recalculado, "Datos")}
        notas = _verificar_y_corregir(cache, calc)
        editable = _con_resultados(base, carpeta / "rentas.xlsx", cache, para_pdf=False)
        para_pdf = _con_resultados(base, t / "rentas.xlsx", cache, para_pdf=True)
        salida_pdf = pdf.a_pdf(para_pdf, carpeta, recalcular=False)
    return editable, salida_pdf, notas


def leer(ruta: Path, refs: list[str], hoja: str = HOJA) -> dict[str, str | None]:
    """Lee valores (texto) de un .xlsx: para las pruebas y para verificar el recálculo de LibreOffice."""
    with zipfile.ZipFile(ruta) as z:
        compartidas = []
        if "xl/sharedStrings.xml" in z.namelist():
            ss = etree.fromstring(z.read("xl/sharedStrings.xml"))
            compartidas = ["".join(si.itertext()) for si in ss.iter(f"{{{M}}}si")]
        sh = etree.fromstring(z.read(_ruta_hoja(z, hoja)))
    out: dict[str, str | None] = {}
    for ref in refs:
        c = sh.find(f".//{{{M}}}c[@r='{ref}']")
        if c is None:
            out[ref] = None
            continue
        t, v = c.get("t"), c.find(f"{{{M}}}v")
        if t == "inlineStr":
            out[ref] = "".join(c.find(f"{{{M}}}is").itertext())
        elif t == "s" and v is not None:
            out[ref] = compartidas[int(v.text)]
        else:
            out[ref] = v.text if v is not None else None
    return out
