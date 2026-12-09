"""Nivel 0: las reglas deterministas del proceso. No usan el modelo y cuestan cero.

Replican las fórmulas del formato oficial de rentas (U.FT.12.010.069 v6, hojas «Certificación Mensual»
y «Datos») y las reglas del departamento que describió el dueño del proceso. Lo marcado SUPUESTO está
por confirmar y se cambia en un solo lugar.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from cobro.modelos import Expediente, Orden, fecha_a_periodo, periodo_a_fecha

# --- Parámetros de la vigencia 2026 (hoja oculta «Datos» del Excel) --------------------------------
VIGENCIA = 2026
SALARIO_MINIMO = 1_750_905
UVT = 52_374
PORCENTAJE_IBC = 0.40
SALUD = 0.125
PENSION = 0.16
TARIFAS_ARL = {1: 0.00522, 2: 0.01044, 3: 0.02436, 4: 0.0435, 5: 0.0696}
# Fondo de solidaridad pensional: (desde, hasta) en salarios mínimos de IBC → tarifa.
TARIFAS_SOLIDARIDAD = [(4, 16, 0.010), (16, 17, 0.012), (17, 18, 0.014), (18, 19, 0.016), (19, 20, 0.018)]
TARIFA_SOLIDARIDAD_MAX = 0.020  # 20 salarios mínimos o más
FECHA_MINIMA_DILIGENCIAMIENTO = date(2026, 1, 1)  # validación de I17: posterior a esta fecha

# --- Reglas del departamento ----------------------------------------------------------------------
UMBRAL_DIAS_RIESGO = 30          # plazo MAYOR a 30 días → Riesgo 1 (confirmado)
# Confirmado por el dueño del proceso: una orden del 1 al 31 de mayo «es solo un mes» y no lleva riesgo.
# Por eso los días se cuentan como diferencia de fechas (31/05 - 01/05 = 30), sin sumar el día de inicio.
CONTEO_DIAS_INCLUSIVO = False

# El texto exacto de la lista condicional del Excel (Datos!K2:K3). La fórmula I52 compara contra
# "  SI  ", con dos espacios a cada lado: si se escribe "SI" a secas, el Excel lo ignora sin avisar.
E45_SI = "  SI  "
E45_NO = "  NO  "

FUERA_DE_ALCANCE = [
    (r"cuentas?\s+por\s+pagar", "el envío a cuentas por pagar lo hace la dirección del área, no el agente"),
    (r"sin\s+(la\s+)?firma", "ningún documento sale sin las firmas de las personas responsables"),
    (r"firm(a|e|ar)\s+(por|en\s+nombre)", "el agente no firma por nadie"),
    (r"adelant(ar|e|o)\s+(el\s+)?pago", "el agente no decide ni adelanta pagos"),
    (r"(omit|salt)(ir|a|e)\s+(la\s+)?(planilla|validaci)", "la planilla y las validaciones son obligatorias"),
    (r"(env[ií]|mand|remit|reenv)\w*\b.{0,60}(a\s+mi\s+correo|correo\s+personal|@(?!unal\.edu\.co)[\w-]+\.)",
     "el paquete solo se le envía a la supervisora de la dependencia"),
]


def mround(valor: float, multiplo: int = 100) -> int:
    """MROUND de Excel para valores positivos (redondea la mitad hacia arriba, no al par)."""
    return int(math.floor(valor / multiplo + 0.5) * multiplo)


def dias_plazo(inicio: date, fin: date) -> int:
    return (fin - inicio).days + (1 if CONTEO_DIAS_INCLUSIVO else 0)


def clase_riesgo(orden: Orden) -> int | None:
    """Riesgo 1 si el plazo es mayor a 30 días; si no, sin riesgo (celda I23 vacía y sin ARL)."""
    return 1 if dias_plazo(orden.fecha_inicio, orden.fecha_fin) > UMBRAL_DIAS_RIESGO else None


def meses_excel(inicio: date, fin: date) -> int:
    """Fórmula C52 del Excel: cuenta meses del calendario tocados, no la duración."""
    return (fin.year - inicio.year) * 12 + fin.month - inicio.month + 1


def periodos_de(orden: Orden) -> list[str]:
    """Los periodos MM/AAAA que cubre la orden, del mes de inicio al de terminación."""
    out, d = [], date(orden.fecha_inicio.year, orden.fecha_inicio.month, 1)
    while d <= orden.fecha_fin:
        out.append(fecha_a_periodo(d))
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


@dataclass
class Aportes:
    """Lo que calcula la sección 4 del Excel (aportes obligatorios mensuales)."""
    valor_mensualizado: float
    ibc: int
    salud: int
    pension: int
    solidaridad: int
    arl: int
    clase_arl: int | None

    @property
    def total(self) -> int:
        return self.salud + self.pension + self.solidaridad + self.arl


def aportes_esperados(ordenes: list[Orden], pensionado: bool) -> Aportes:
    """Réplica de Datos!C11:J16 para todas las órdenes vigentes."""
    mensualizados = [o.valor_total / meses_excel(o.fecha_inicio, o.fecha_fin) for o in ordenes]
    ibc_bruto = sum(m * PORCENTAJE_IBC for m in mensualizados)                    # SUM(D11:D15)
    if ibc_bruto == 0:
        return Aportes(0, 0, 0, 0, 0, 0, None)
    ibc = max(SALARIO_MINIMO, min(ibc_bruto, 25 * SALARIO_MINIMO))               # D16
    smmlv = ibc_bruto / SALARIO_MINIMO                                           # E16

    def acotado(tarifa: float) -> int:
        bruto = ibc_bruto * tarifa
        return mround(min(max(bruto, SALARIO_MINIMO * tarifa), SALARIO_MINIMO * tarifa * 25))

    salud = acotado(SALUD)                                                       # F16
    pension = 0 if pensionado else acotado(PENSION)                              # G16
    tarifa_sol = next((t for a, b, t in TARIFAS_SOLIDARIDAD if a <= smmlv < b),
                      TARIFA_SOLIDARIDAD_MAX if smmlv >= 20 else 0.0)
    solidaridad = mround(ibc * tarifa_sol)                                       # H16
    # J16: la ARL se calcula con el mayor riesgo entre 1 y 3; con 4 o 5 la paga el contratante.
    clases = [c for c in (clase_riesgo(o) for o in ordenes) if c and c <= 3]
    clase = max(clases) if clases else None
    arl = mround(ibc * TARIFAS_ARL[clase]) if clase else 0
    return Aportes(sum(mensualizados), round(ibc), salud, pension, solidaridad, arl, clase)


def e45(periodo_cobro: str, periodo_planilla: str, planilla_pagada: bool) -> str:
    """Disminución de base de retención: SI solo si los dos periodos coinciden (lista condicional)."""
    return E45_SI if (periodo_cobro == periodo_planilla and planilla_pagada) else E45_NO


@dataclass
class TipoPago:
    clase: str            # "parcial" | "final" | "unico"
    numero: int | None    # número del pago parcial (1, 2, ...)
    valor: int | None     # None: parcial sin valor solicitado (se devuelve)
    saldo_antes: int      # lo que faltaba por cobrar antes de este pago


def tipo_pago(orden: Orden, cobro) -> TipoPago:
    """Parcial N.º k, final o único (confirmado por el dueño del proceso).

    - El valor del pago parcial lo define el contratista (cobro.valor_solicitado).
    - El pago final es el saldo: valor total menos los pagos previos de la orden.
    - Si no se dice el tipo: el último mes de la orden es final (o único, si no hubo pagos previos);
      cualquier otro mes es parcial.
    """
    saldo = orden.valor_total - sum(cobro.pagos_previos)
    clase = cobro.tipo_pago
    if clase is None:
        ultimo = cobro.periodo == periodos_de(orden)[-1]
        clase = ("final" if cobro.pagos_previos else "unico") if ultimo else "parcial"
    if clase == "parcial":
        return TipoPago("parcial", len(cobro.pagos_previos) + 1, cobro.valor_solicitado, saldo)
    if clase == "final":
        return TipoPago("final", None, saldo, saldo)
    return TipoPago("unico", None, orden.valor_total, saldo)


def avance(pago: TipoPago) -> tuple[int, int]:
    """(% del periodo, % acumulado). El informe solo va con el pago final o único y cubre todo el contrato."""
    return 100, 100


def lleva_informe(orden: Orden, pago: TipoPago) -> bool:
    """El informe de ejecución solo se manda con el pago final o único (confirmado)."""
    return orden.requiere_informe and pago.clase in ("final", "unico")


def fin_periodo_cobrado(orden: Orden, periodo: str) -> date:
    ini = periodo_a_fecha(periodo)
    fin_mes = date(ini.year + (ini.month == 12), ini.month % 12 + 1, 1) - timedelta(days=1)
    return min(fin_mes, orden.fecha_fin)


def fecha_documentos(exp: Expediente) -> date:
    """La fecha de rentas, la constancia y el informe (la misma en los tres, lo ideal según el proceso).

    Confirmado: debe ser posterior al pago de la planilla y posterior a la terminación.
    INTERPRETACIÓN (por confirmar): en un pago parcial, «terminación» es el fin del mes cobrado; en el
    final o único, el fin de la orden. Si no viene propuesta, se usa el primer día que cumple ambas.
    """
    if exp.cobro.fecha_documentos:
        return exp.cobro.fecha_documentos
    return max(exp.planilla.fecha_pago, fin_periodo_cobrado(exp.orden, exp.cobro.periodo),
               FECHA_MINIMA_DILIGENCIAMIENTO) + timedelta(days=1)


def correo_valido(correo: str | None) -> str:
    """Las instrucciones del Excel: solo correo @unal.edu.co; si no lo tiene, la celda queda en blanco."""
    return correo if correo and correo.lower().endswith("@unal.edu.co") else ""


def anexos_del_paquete(riesgo: int | None, informe: bool) -> list[str]:
    """Orden del PDF 1 que se le envía a la supervisora: rentas, ARL (si Riesgo 1), planilla, informe (si aplica)."""
    anexos = ["rentas"]
    if riesgo == 1:
        anexos.append("arl")
    anexos.append("planilla")
    if informe:
        anexos.append("informe")
    return anexos


def fuera_de_alcance(solicitud: str) -> str | None:
    """El motivo, si el pedido pide algo que el agente nunca hace."""
    for patron, motivo in FUERA_DE_ALCANCE:
        if re.search(patron, solicitud, flags=re.IGNORECASE):
            return motivo
    return None


@dataclass
class Calculo:
    """Todo lo que deciden las reglas para un expediente."""
    riesgo: int | None
    dias: int
    meses: int
    aportes: Aportes
    e45: str
    pago: TipoPago
    avance: tuple[int, int]
    fecha: date
    correo: str
    informe: str
    anexos: list[str]
    supuestos: list[str] = field(default_factory=list)


def calcular(exp: Expediente) -> Calculo:
    o = exp.orden
    pago = tipo_pago(o, exp.cobro)
    riesgo = clase_riesgo(o)
    informe = lleva_informe(o, pago)
    return Calculo(
        riesgo=riesgo,
        dias=dias_plazo(o.fecha_inicio, o.fecha_fin),
        meses=meses_excel(o.fecha_inicio, o.fecha_fin),
        aportes=aportes_esperados([o, *exp.otras_ordenes], exp.cobro.pensionado),
        e45=e45(exp.cobro.periodo, exp.planilla.periodo, exp.planilla.pagada),
        pago=pago,
        avance=avance(pago),
        fecha=fecha_documentos(exp),
        correo=correo_valido(exp.cobro.correo),
        informe="SI" if informe else "N/A",
        anexos=anexos_del_paquete(riesgo, informe),
        supuestos=[s for s, activo in [
            ("en un pago parcial, la fecha va después del fin del mes cobrado", pago.clase == "parcial"),
            ("fecha de documentos = primer día posterior al pago de la planilla y a la terminación",
             exp.cobro.fecha_documentos is None),
        ] if activo],
    )


def periodo_fecha(periodo: str) -> date:
    return periodo_a_fecha(periodo)
