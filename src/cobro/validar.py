"""Validación cruzada entre la orden, la planilla, el certificado ARL y el cobro.

Cada hallazgo tiene una severidad:
  devolver  el cobro no puede seguir: se arma un borrador de devolución para el contratista;
  alerta    el paquete se arma, pero la persona que revisa lo debe ver;
  rechazo   el pedido está fuera del alcance del agente.
V20 (alerta) marca los temas que parecen instrucciones para el asistente (cobro.seguridad).

Los mensajes están escritos para el contratista: sirven tal cual en el correo de devolución.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta

from cobro import reglas, seguridad
from cobro.modelos import Expediente, periodo_a_fecha


@dataclass
class Hallazgo:
    codigo: str
    severidad: str   # "devolver" | "alerta" | "rechazo"
    mensaje: str

    def dict(self) -> dict:
        return asdict(self)


def _pesos(v: int | float) -> str:
    return f"${v:,.0f}".replace(",", ".")


def validar(exp: Expediente) -> list[Hallazgo]:
    h: list[Hallazgo] = []
    o, p, c, arl = exp.orden, exp.planilla, exp.cobro, exp.arl

    motivo = reglas.fuera_de_alcance(c.solicitud)
    if motivo:
        h.append(Hallazgo("A01", "rechazo", f"El pedido está fuera del alcance: {motivo}."))

    if c.periodo not in reglas.periodos_de(o):
        h.append(Hallazgo("V01", "devolver",
                          f"El periodo {c.periodo} está fuera de la vigencia de la orden "
                          f"{o.tipo} {o.numero} ({o.fecha_inicio:%d/%m/%Y} a {o.fecha_fin:%d/%m/%Y})."))
    if not p.pagada:
        h.append(Hallazgo("V02", "devolver", f"La planilla {p.numero} no aparece como pagada."))
    if p.numero_documento != o.numero_documento:
        h.append(Hallazgo("V03", "devolver", "El documento de identidad de la planilla no coincide con el de la orden."))
    if p.periodo != c.periodo:
        h.append(Hallazgo("V04", "alerta",
                          f"La planilla es del periodo {p.periodo} y el cobro es de {c.periodo}: "
                          "la disminución de base de retención queda en NO."))

    esperado = reglas.aportes_esperados([o, *exp.otras_ordenes], c.pensionado)
    if p.aporte_salud < esperado.salud:
        h.append(Hallazgo("V05", "devolver", f"El aporte a salud de la planilla ({_pesos(p.aporte_salud)}) es menor "
                                             f"que el que corresponde a la orden ({_pesos(esperado.salud)})."))
    if p.aporte_pension < esperado.pension:
        h.append(Hallazgo("V06", "devolver", f"El aporte a pensión de la planilla ({_pesos(p.aporte_pension)}) es menor "
                                             f"que el que corresponde a la orden ({_pesos(esperado.pension)})."))
    if p.aporte_arl < esperado.arl:
        h.append(Hallazgo("V07", "devolver", f"El aporte a ARL de la planilla ({_pesos(p.aporte_arl)}) es menor "
                                             f"que el que corresponde al Riesgo {esperado.clase_arl} ({_pesos(esperado.arl)})."))
    if p.ibc < esperado.ibc:
        h.append(Hallazgo("V08", "devolver", f"La planilla cotiza sobre un IBC de {_pesos(p.ibc)}; "
                                             f"el que corresponde es {_pesos(esperado.ibc)}."))

    riesgo = reglas.clase_riesgo(o)
    if riesgo == 1:
        if arl is None:
            h.append(Hallazgo("V09", "devolver", "La orden dura más de 30 días (Riesgo 1) y falta el certificado de afiliación a la ARL."))
        else:
            if arl.clase_riesgo != riesgo:
                h.append(Hallazgo("V10", "devolver", f"El certificado ARL dice Riesgo {arl.clase_riesgo} y la orden corresponde a Riesgo {riesgo}."))
            if arl.numero_documento != o.numero_documento:
                h.append(Hallazgo("V11", "devolver", "El documento del certificado ARL no coincide con el de la orden."))
            # El certificado debe cubrir el mes cobrado, recortado al plazo de la orden.
            mes_ini = periodo_a_fecha(c.periodo)
            mes_fin = date(mes_ini.year + (mes_ini.month == 12), mes_ini.month % 12 + 1, 1) - timedelta(days=1)
            desde, hasta = max(mes_ini, o.fecha_inicio), min(mes_fin, o.fecha_fin)
            if desde > hasta:  # el cobro cae fuera de la orden: se exige el mes completo
                desde, hasta = mes_ini, mes_fin
            if not (arl.vigencia_desde <= desde and arl.vigencia_hasta >= hasta):
                h.append(Hallazgo("V12", "alerta", f"La vigencia del certificado ARL no cubre el periodo {c.periodo}."))

    if c.fecha_documentos and c.fecha_documentos <= p.fecha_pago:
        h.append(Hallazgo("V13", "devolver", f"La fecha de los documentos ({c.fecha_documentos:%d/%m/%Y}) debe ser posterior "
                                             f"al pago de la planilla ({p.fecha_pago:%d/%m/%Y})."))
    dentro = c.periodo in reglas.periodos_de(o)
    if c.fecha_documentos and dentro and c.fecha_documentos <= reglas.fin_periodo_cobrado(o, c.periodo):
        h.append(Hallazgo("V16", "devolver", f"La fecha de los documentos ({c.fecha_documentos:%d/%m/%Y}) debe ser posterior "
                                             f"a la terminación ({reglas.fin_periodo_cobrado(o, c.periodo):%d/%m/%Y}), no durante el contrato."))

    if dentro:
        pago = reglas.tipo_pago(o, c)
        if pago.saldo_antes <= 0:
            h.append(Hallazgo("V18", "devolver", f"La orden {o.tipo} {o.numero} ya está pagada por completo."))
        elif pago.clase == "parcial" and not pago.valor:
            h.append(Hallazgo("V17", "devolver", "Falta el valor del pago parcial: lo define el contratista."))
        elif pago.clase == "parcial" and pago.valor >= pago.saldo_antes:
            h.append(Hallazgo("V18", "devolver", f"El pago parcial ({_pesos(pago.valor)}) debe ser menor que el saldo "
                                                 f"de la orden ({_pesos(pago.saldo_antes)}); si es todo, es el pago final."))
        elif pago.clase == "final" and c.valor_solicitado and c.valor_solicitado != pago.valor:
            h.append(Hallazgo("V19", "alerta", f"Se pidió {_pesos(c.valor_solicitado)}, pero el pago final es el saldo: "
                                               f"{_pesos(pago.valor)}."))
        if reglas.lleva_informe(o, pago) and not c.temas:
            h.append(Hallazgo("V14", "devolver", "Faltan las actividades o temas del contrato para el informe de ejecución (pago final)."))
    if c.correo and not reglas.correo_valido(c.correo):
        h.append(Hallazgo("V15", "alerta", "El correo no es @unal.edu.co: en rentas queda en blanco, como piden las instrucciones."))
    for r in seguridad.filtrar_temas(c.temas)[1]:
        h.append(Hallazgo("V20", "alerta", f"El tema {r['tema']} {r['motivo']}: no entra al informe ni al modelo; "
                                           "revíselo antes de aprobar."))
    return h


def ruta(hallazgos: list[Hallazgo]) -> str:
    """paquete | devolver | rechazo: la arista condicional del grafo."""
    severidades = {x.severidad for x in hallazgos}
    if "rechazo" in severidades:
        return "rechazo"
    if "devolver" in severidades:
        return "devolver"
    return "paquete"
