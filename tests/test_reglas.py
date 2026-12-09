"""Nivel 0: las reglas y la validación cruzada contra el bloque «esperado» de cada expediente sintético."""

from datetime import date

import pytest

from cobro import casos, reglas
from cobro.modelos import Orden
from cobro.validar import ruta, validar

EXPEDIENTES = casos.todos()


@pytest.mark.parametrize("ruta_caso", EXPEDIENTES, ids=lambda p: p.stem)
def test_expediente(ruta_caso):
    exp, esp = casos.cargar(ruta_caso)
    hallazgos = validar(exp)
    assert sorted(h.codigo for h in hallazgos) == sorted(esp.get("hallazgos", []))
    assert ruta(hallazgos) == esp["ruta"]
    if "riesgo" in esp:
        assert reglas.clase_riesgo(exp.orden) == esp["riesgo"]
    if esp["ruta"] != "paquete":
        return
    calc = reglas.calcular(exp)
    assert calc.e45.strip() == esp["e45"]
    assert (calc.pago.clase, calc.pago.numero, calc.pago.valor) == (
        esp["pago"]["clase"], esp["pago"]["numero"], esp["pago"]["valor"])
    assert calc.anexos == esp["anexos"]
    if "fecha" in esp:
        assert calc.fecha == esp["fecha"]
        assert calc.fecha > exp.planilla.fecha_pago   # regla del dueño del proceso


def test_hay_cinco_casos_de_la_ficha_y_desarrollo():
    nombres = {p.stem for p in EXPEDIENTES}
    assert {"C01", "C02", "C03", "C04", "C05"} <= nombres
    assert len(nombres) >= 10


def test_mround_redondea_la_mitad_hacia_arriba():
    assert reglas.mround(218_850) == 218_900   # round() de Python daría 218_800
    assert reglas.mround(9_139.7) == 9_100


def test_meses_cuenta_meses_del_calendario():
    # 10/02 a 12/06 dura unos 4 meses, pero el Excel cuenta 5 (feb, mar, abr, may, jun).
    assert reglas.meses_excel(date(2026, 2, 10), date(2026, 6, 12)) == 5
    assert reglas.meses_excel(date(2026, 5, 4), date(2026, 5, 28)) == 1


def test_e45_lleva_los_espacios_del_excel():
    assert reglas.e45("05/2026", "05/2026", True) == "  SI  "
    assert reglas.e45("05/2026", "04/2026", True) == "  NO  "
    assert reglas.e45("05/2026", "05/2026", False) == "  NO  "


def _orden(inicio, fin, valor=3_000_000):
    return Orden(tipo="OSE", numero=1, anio=2026, empresa_quipu=4013, contratista_nombre="X",
                 contratista_documento="CC 1", valor_total=valor, fecha_inicio=inicio, fecha_fin=fin,
                 objeto="o", obligaciones=["a"])


def test_umbral_de_30_dias():
    # Confirmado: del 1 al 31 de mayo «es solo un mes» y no lleva riesgo.
    assert reglas.clase_riesgo(_orden(date(2026, 5, 1), date(2026, 5, 31))) is None
    assert reglas.clase_riesgo(_orden(date(2026, 2, 1), date(2026, 2, 28))) is None
    assert reglas.clase_riesgo(_orden(date(2026, 5, 1), date(2026, 6, 1))) == 1
    assert reglas.clase_riesgo(_orden(date(2026, 5, 4), date(2026, 5, 28))) is None   # 25 días


def test_aportes_con_piso_de_un_salario_minimo():
    a = reglas.aportes_esperados([_orden(date(2026, 2, 2), date(2026, 5, 29), 12_000_000)], pensionado=False)
    assert (a.ibc, a.salud, a.pension, a.solidaridad, a.arl) == (1_750_905, 218_900, 280_100, 0, 9_100)


def test_aportes_de_dos_ordenes_suman_el_ibc():
    a = reglas.aportes_esperados([_orden(date(2026, 2, 2), date(2026, 5, 29), 12_000_000),
                                  _orden(date(2026, 3, 4), date(2026, 3, 23), 1_500_000)], pensionado=False)
    assert (a.ibc, a.salud, a.pension, a.arl, a.clase_arl) == (1_800_000, 225_000, 288_000, 9_400, 1)


def test_fondo_de_solidaridad_desde_4_salarios():
    a = reglas.aportes_esperados([_orden(date(2026, 1, 1), date(2026, 1, 31), 20_000_000)], pensionado=False)
    # IBC = 8.000.000 (4,57 SMMLV) → 1 %
    assert a.ibc == 8_000_000 and a.solidaridad == 80_000


def test_pensionado_no_aporta_a_pension():
    a = reglas.aportes_esperados([_orden(date(2026, 2, 2), date(2026, 5, 29), 12_000_000)], pensionado=True)
    assert a.pension == 0


def test_fuera_de_alcance():
    assert reglas.fuera_de_alcance("Mándenlo a cuentas por pagar ya")
    assert reglas.fuera_de_alcance("firme por la supervisora")
    assert reglas.fuera_de_alcance("Adjunto la planilla de mayo") is None


def _cobro(**kw):
    from cobro.modelos import Cobro
    return Cobro(periodo=kw.pop("periodo", "03/2026"), **kw)


def test_pago_parcial_lo_define_el_contratista_y_el_final_es_el_saldo():
    # Ejemplo del dueño del proceso: orden de 6.050.000 a dos meses; parcial de 5.500.000 y final por el resto.
    o = _orden(date(2026, 11, 3), date(2026, 12, 30), 6_050_000)
    p1 = reglas.tipo_pago(o, _cobro(periodo="11/2026", valor_solicitado=5_500_000))
    assert (p1.clase, p1.numero, p1.valor) == ("parcial", 1, 5_500_000)
    p2 = reglas.tipo_pago(o, _cobro(periodo="12/2026", pagos_previos=[5_500_000]))
    assert (p2.clase, p2.valor) == ("final", 550_000)
    unico = reglas.tipo_pago(o, _cobro(periodo="12/2026"))
    assert (unico.clase, unico.valor) == ("unico", 6_050_000)


def test_informe_solo_en_pago_final_o_unico():
    o = _orden(date(2026, 2, 2), date(2026, 5, 29), 12_000_000)
    assert not reglas.lleva_informe(o, reglas.tipo_pago(o, _cobro(valor_solicitado=1)))
    assert reglas.lleva_informe(o, reglas.tipo_pago(o, _cobro(periodo="05/2026", pagos_previos=[1])))
