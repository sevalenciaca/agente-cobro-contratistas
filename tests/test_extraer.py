"""La lectura de los PDF (reglas y modelo grabado) y la memoria por contrato."""

import pytest
from reportlab.pdfgen import canvas

from cobro import casos, extraer, grafo, registro, sinteticos
from cobro.evaluar_extraccion import CAMPOS, _igual


@pytest.mark.parametrize("ruta", casos.todos(), ids=lambda r: r.stem)
def test_reglas_leen_el_formato_a(ruta, tmp_path):
    exp, _ = casos.cargar(ruta)
    archivos = sinteticos.generar(ruta, tmp_path)
    esperado = {"orden": exp.orden.model_dump(), "planilla": exp.planilla.model_dump(),
                "arl": exp.arl.model_dump() if exp.arl else None}
    for tipo in ("orden", "planilla") + (("arl",) if exp.arl else ()):
        campos, reg = extraer.leer(tipo, archivos[tipo], "apagado")
        assert reg["fuente"] == "reglas"
        malos = [c for c in CAMPOS[tipo] if not _igual(campos.get(c), esperado[tipo].get(c))]
        assert not malos, f"{tipo}: {malos}"


def test_reglas_no_leen_otro_formato_y_el_modelo_grabado_si(tmp_path):
    exp, _ = casos.cargar(casos.CARPETA / "C04.yaml")
    pdf = sinteticos.planilla_pdf_b(exp, tmp_path / "b.pdf")
    reglas_, _r = extraer.leer("planilla", pdf, "apagado")
    assert reglas_["numero"] is None and reglas_["periodo"] is None
    leido, reg = extraer.leer("planilla", pdf, "grabado")
    assert reg["fuente"] == "llm" and reg["modo"] == "grabado"
    assert leido["numero"] == exp.planilla.numero and leido["periodo"] == exp.planilla.periodo
    assert leido["aporte_pension"] == exp.planilla.aporte_pension


def test_el_modelo_no_ve_nombre_ni_cedula(tmp_path):
    exp, _ = casos.cargar(casos.CARPETA / "C04.yaml")
    texto = extraer.leer_texto(sinteticos.generar(casos.CARPETA / "C04.yaml", tmp_path)["orden"])
    nombre, doc = extraer.identidad(texto)
    assert (nombre, doc) == (exp.orden.contratista_nombre, exp.orden.contratista_documento)
    limpio = extraer.tachar(texto, nombre, doc)
    assert exp.orden.contratista_nombre not in limpio and "1000000004" not in limpio and "[DOCUMENTO]" in limpio


def test_rechaza_un_pdf_que_no_es_sintetico(tmp_path):
    pdf = tmp_path / "real.pdf"
    c = canvas.Canvas(str(pdf))
    c.drawString(72, 720, "COMPROBANTE DE PAGO PILA 123456789")
    c.save()
    with pytest.raises(extraer.DocumentoNoSintetico):
        extraer.leer("planilla", pdf, "apagado")


def test_registro_recuerda_y_propone(tmp_path, monkeypatch):
    monkeypatch.setattr(grafo, "DATOS", tmp_path)
    exp, _ = casos.cargar(casos.CARPETA / "C01.yaml")   # OSE de 4 meses, parcial 2 en marzo
    cid = registro.guardar_contrato(exp.orden, exp.arl, exp.cobro.correo, False, [3_000_000], origen="C01")
    assert cid == "K01" and registro.contrato(cid)["orden"] == exp.orden
    assert registro.proximo_periodo(cid) == "03/2026"
    p = registro.propuesta(cid, "03/2026")
    assert p["clase"] == "parcial" and p["numero"] == 2 and not p["informe"]
    registro.agregar_cobro(cid, "03/2026", 3_000_000, "K01-20260404-120000", "esperando_aprobacion")
    assert registro.pagos_previos(cid) == [3_000_000]          # sin aprobar no cuenta
    registro.actualizar_estado("K01-20260404-120000", "enviado")
    assert registro.pagos_previos(cid) == [3_000_000, 3_000_000]
    assert registro.proximo_periodo(cid) == "04/2026"
    e = registro.expediente(cid, exp.planilla, "03/2026", 3_000_000, [])
    assert e.cobro.pagos_previos == [3_000_000, 3_000_000] and e.cobro.correo == exp.cobro.correo
