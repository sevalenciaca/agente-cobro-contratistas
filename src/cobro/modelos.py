"""Los datos de un expediente de cobro. Son los mismos esquemas que usará la extracción con LLM.

Todos los datos de prueba son sintéticos (Ley 1581 de 2012).
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

# Tipos de orden que acepta la lista desplegable del formato de rentas (celdas D23:D27).
TIPOS_ORDEN_RENTAS = ("OPS", "OSE", "OCO", "OFS", "OSF", "OEF", "OFO", "ODO", "OOF",
                      "RAG", "RFV", "RES", "RPC", "RPS", "RPE", "RVE")

PATRON_PERIODO = re.compile(r"^(0[1-9]|1[0-2])/(20\d\d)$")


def validar_periodo(valor: str) -> str:
    if not PATRON_PERIODO.match(valor):
        raise ValueError(f"periodo {valor!r}: debe ser MM/AAAA")
    return valor


def periodo_a_fecha(periodo: str) -> date:
    """«05/2026» → 1 de mayo de 2026 (así lo guarda el Excel en C41 y C42)."""
    mes, anio = periodo.split("/")
    return date(int(anio), int(mes), 1)


def fecha_a_periodo(fecha: date) -> str:
    return f"{fecha.month:02d}/{fecha.year}"


class Orden(BaseModel):
    """La orden contractual (OSE de los docentes; OPS en otros casos)."""
    tipo: Literal[TIPOS_ORDEN_RENTAS]
    numero: int = Field(gt=0)
    anio: int
    empresa_quipu: int = Field(gt=1000, description="código de la empresa en QUIPU (validación del Excel: > 1000)")
    codigo_sgf: str | None = Field(None, description="código de la empresa en el SGF; la constancia pide «SGF - QUIPU»")
    contratista_nombre: str
    contratista_documento: str = Field(description="tipo y número, p. ej. «CC 1000000001»")
    valor_total: int = Field(gt=1)
    fecha_inicio: date
    fecha_fin: date
    objeto: str
    obligaciones: list[str] = Field(min_length=1)
    requiere_informe: bool = True

    @property
    def numero_documento(self) -> str:
        return re.sub(r"\D", "", self.contratista_documento)


class Planilla(BaseModel):
    """El comprobante de pago de la planilla PILA que envía el contratista."""
    numero: str
    documento: str
    fecha_pago: date
    periodo: str = Field(description="periodo de cotización, MM/AAAA")
    pagada: bool
    ibc: int
    aporte_salud: int
    aporte_pension: int
    aporte_arl: int = 0
    operador: str = ""

    _p = field_validator("periodo")(validar_periodo)

    @property
    def numero_documento(self) -> str:
        return re.sub(r"\D", "", self.documento)


class CertificadoARL(BaseModel):
    documento: str
    clase_riesgo: int = Field(ge=1, le=5)
    vigencia_desde: date
    vigencia_hasta: date

    @property
    def numero_documento(self) -> str:
        return re.sub(r"\D", "", self.documento)


class Cobro(BaseModel):
    """Lo que se pide en este cobro."""
    periodo: str
    correo: str | None = Field(None, description="sale de la solicitud del CDP; en blanco si no es @unal.edu.co")
    pensionado: bool = False
    tipo_pago: Literal["parcial", "final", "unico"] | None = Field(None, description="si falta, se infiere del periodo y los pagos previos")
    valor_solicitado: int | None = Field(None, description="el pago parcial lo define el contratista")
    pagos_previos: list[int] = Field(default_factory=list, description="valores ya cobrados de esta orden (memoria por número de orden)")
    fecha_documentos: date | None = Field(None, description="si falta, la propone la regla de fechas")
    temas: list[str] = Field(default_factory=list, description="temas dictados en el periodo")
    solicitud: str = Field("", description="texto libre del pedido; se revisa contra el alcance")

    _p = field_validator("periodo")(validar_periodo)


class Expediente(BaseModel):
    caso_id: str
    orden: Orden
    otras_ordenes: list[Orden] = Field(default_factory=list, description="otras órdenes vigentes (filas 24-27 de rentas)")
    planilla: Planilla
    arl: CertificadoARL | None = None
    cobro: Cobro
    # Rutas de los PDF originales que se anexan al paquete (planilla y certificado ARL).
    archivo_planilla: Path | None = None
    archivo_arl: Path | None = None
