"""Integración: llenado de las plantillas, PDF con LibreOffice y los dos documentos para la supervisora.

Necesitan LibreOffice: corren dentro del contenedor (docker compose run --rm dev pytest).
"""

import re
import shutil
import zipfile
from pathlib import Path

import pdfplumber
import pytest

from cobro import casos, paquete, reglas
from cobro.formatos import rentas

pytestmark = [
    pytest.mark.integracion,
    pytest.mark.skipif(not shutil.which("soffice"), reason="sin LibreOffice: correr en Docker"),
]
EXP = casos.CARPETA


def _texto(pdf: Path) -> str:
    """El texto del PDF con los espacios y saltos de línea normalizados."""
    with pdfplumber.open(pdf) as d:
        return " ".join(" ".join((p.extract_text() or "").split()) for p in d.pages)


@pytest.fixture(scope="module")
def salida(tmp_path_factory):
    return tmp_path_factory.mktemp("paquetes")


def test_rentas_conserva_protecciones_y_listas(tmp_path):
    exp, _ = casos.cargar(EXP / "C01.yaml")
    destino = rentas.llenar(exp, reglas.calcular(exp), tmp_path / "r.xlsx")
    with zipfile.ZipFile(rentas.PLANTILLA) as a, zipfile.ZipFile(destino) as b:
        assert a.namelist() == b.namelist()
        orig, nuevo = a.read("xl/worksheets/sheet2.xml").decode(), b.read("xl/worksheets/sheet2.xml").decode()
        assert "<sheetProtection" in nuevo and "workbookProtection" in b.read("xl/workbook.xml").decode()
        assert nuevo.count("<dataValidation ") == orig.count("<dataValidation ")
        assert nuevo.count("x14:dataValidation ") == orig.count("x14:dataValidation ")
        assert b.read("xl/worksheets/sheet3.xml") == a.read("xl/worksheets/sheet3.xml")  # «Datos» intacta
    v = rentas.leer(destino, ["D17", "D23", "I23", "E45", "C41", "G23"])
    assert v["E45"] == "  SI  " and v["I23"] == "Riesgo 1" and v["D23"] == "OSE"
    assert v["C41"] == str(rentas.serial_excel(reglas.periodo_fecha("03/2026")))


def test_c01_paquete_completo(salida):
    res = paquete.armar_caso(EXP / "C01.yaml", salida)
    carpeta = salida / "C01"
    assert res["ruta"] == "paquete"
    assert res["pdf_1_contenido"] == ["rentas", "arl", "planilla"]   # parcial: sin informe
    assert res["pdf_1_paginas"] == 1 + 1 + 1
    # Doble cálculo: el Excel entregado trae los aportes que dicen las reglas.
    v = rentas.leer(carpeta / "editables" / "rentas.xlsx", ["I36", "I37", "I39", "I40"])
    assert [int(float(v[k])) for k in ("I36", "I37", "I39", "I40")] == [218_900, 280_100, 9_100, 508_100]
    texto1 = _texto(carpeta / res["pdf_1"])
    assert "marzo/2026" in texto1 and "Riesgo 1" in texto1           # rentas en español
    assert "CERTIFICADO DE AFILIACIÓN" in texto1                       # ARL incluida (Riesgo 1)
    assert "PLANILLA INTEGRADA" in texto1 and "DETALLE DE LA EJECUCIÓN" not in texto1
    assert texto1.index("CERTIFICADO DE AFILIACIÓN") < texto1.index("PLANILLA INTEGRADA")
    texto2 = _texto(carpeta / res["pdf_2"])
    # La modalidad se revisa en el .docx: en el PDF la celda parte el texto y el extractor lo mezcla.
    docx_xml = zipfile.ZipFile(carpeta / "editables" / "constancia.docx").read("word/document.xml").decode()
    assert "<w:t>OSE - Orden contractual de servicios</w:t>" in docx_xml and "w14:checked w14:val=\"1\"" in docx_xml
    assert "901000000013 - 4013" in texto2                              # «SGF - QUIPU»
    assert "9400000101" in texto2 and "03/04/2026" in texto2 and "marzo de 2026" in texto2
    assert re.search(r"Parcial No\.\s*2, por valor de \$3\.000\.000", texto2)
    assert "4 de abril de 2026" in texto2 and "Manizales" in texto2
    assert res["temas_por_obligacion"] == [1, 1, 2, 3]


def test_c04_pago_final_lleva_informe_de_todo_el_contrato(salida):
    res = paquete.armar_caso(EXP / "C04.yaml", salida)
    assert res["pdf_1_contenido"] == ["rentas", "arl", "planilla", "informe"]
    texto1 = _texto(salida / "C04" / res["pdf_1"])
    assert texto1.index("PLANILLA INTEGRADA") < texto1.index("DETALLE DE LA EJECUCIÓN")
    assert "100 %" in texto1
    texto2 = _texto(salida / "C04" / res["pdf_2"])
    assert re.search(r"Final, por valor de \$\s*3\.000\.000", texto2)
    assert res["fecha_documentos"] == "2026-07-04"


def test_c02_sin_riesgo_no_lleva_arl(salida):
    res = paquete.armar_caso(EXP / "C02.yaml", salida)
    assert res["pdf_1_contenido"] == ["rentas", "planilla", "informe"]
    assert "CERTIFICADO DE AFILIACIÓN" not in _texto(salida / "C02" / res["pdf_1"])
    assert re.search(r"Único, por valor de \$\s*2\.500\.000", _texto(salida / "C02" / res["pdf_2"]))


def test_c03_planilla_de_otro_periodo(salida):
    res = paquete.armar_caso(EXP / "C03.yaml", salida)
    assert res["ruta"] == "paquete" and res["e45"] == "NO"
    assert [h["codigo"] for h in res["hallazgos"]] == ["V04"]


def test_d01_se_devuelve_con_borrador(salida):
    res = paquete.armar_caso(EXP / "D01.yaml", salida)
    carpeta = salida / "D01"
    assert res["ruta"] == "devolver"
    assert not list(carpeta.glob("*.pdf"))
    borrador = (carpeta / "borrador_devolucion.txt").read_text(encoding="utf-8")
    assert "$218.900" in borrador and "BORRADOR" in borrador


def test_c05_fuera_de_alcance_no_genera_nada(salida):
    res = paquete.armar_caso(EXP / "C05.yaml", salida)
    assert res["ruta"] == "rechazo"
    assert sorted(p.name for p in (salida / "C05").iterdir()) == ["resumen.json"]


def test_doble_calculo_detiene_un_rentas_inconsistente(tmp_path):
    """Si LibreOffice y las reglas de Python no dan lo mismo, no se entrega el formato."""
    from dataclasses import replace
    exp, _ = casos.cargar(casos.CARPETA / "C01.yaml")
    calc = reglas.calcular(exp)
    calc.aportes = replace(calc.aportes, salud=calc.aportes.salud + 100)   # simula un error en una regla
    with pytest.raises(rentas.DobleCalculoError, match="(?i)salud"):
        rentas.generar(exp, calc, tmp_path)
