"""La memoria del agente: cada contrato se registra una vez y cada cobro mensual queda anotado.

Con esto el contratista no repite nada: el agente recuerda la orden, el certificado ARL, el correo, si es
pensionado y lo ya cobrado (saldo y número del pago parcial). Cada mes solo entra la planilla.

Privacidad (Ley 1581): se guardan solo los datos del contrato, mientras dure, y nada de un contrato se usa en
otro. En el curso todo es sintético. SQLite en datos/registro.sqlite (el mismo volumen de los checkpoints).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from cobro import grafo, reglas
from cobro.modelos import CertificadoARL, Cobro, Expediente, Orden, Planilla, fecha_a_periodo

ESTADOS_PAGADOS = ("enviado",)   # el cobro llegó a la supervisora: cuenta como pagado para el saldo


def _db() -> sqlite3.Connection:
    ruta = Path(grafo.DATOS) / "registro.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE IF NOT EXISTS contratos (
            id TEXT PRIMARY KEY, orden TEXT NOT NULL, arl TEXT, correo TEXT, pensionado INTEGER NOT NULL DEFAULT 0,
            pagos_anteriores TEXT NOT NULL DEFAULT '[]', origen TEXT, creado TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS cobros (
            id INTEGER PRIMARY KEY AUTOINCREMENT, contrato_id TEXT NOT NULL REFERENCES contratos(id),
            periodo TEXT NOT NULL, valor INTEGER, hilo TEXT UNIQUE, estado TEXT NOT NULL, creado TEXT NOT NULL);
    """)
    return con


def nuevo_id() -> str:
    """K01, K02, … (cabe en el identificador de hilo de la web: letra + dos dígitos)."""
    with _db() as con:
        n = con.execute("SELECT COUNT(*) FROM contratos").fetchone()[0]
    return f"K{n + 1:02d}"


def guardar_contrato(orden: Orden, arl: CertificadoARL | None, correo: str | None, pensionado: bool,
                     pagos_anteriores: list[int] | None = None, origen: str = "") -> str:
    cid = nuevo_id()
    with _db() as con:
        con.execute("INSERT INTO contratos VALUES (?,?,?,?,?,?,?,?)",
                    (cid, orden.model_dump_json(), arl.model_dump_json() if arl else None, correo or None,
                     int(pensionado), json.dumps(pagos_anteriores or []), origen,
                     datetime.now().isoformat(timespec="seconds")))
    return cid


def contrato(cid: str) -> dict | None:
    with _db() as con:
        f = con.execute("SELECT * FROM contratos WHERE id = ?", (cid,)).fetchone()
    if not f:
        return None
    return {"id": f["id"], "orden": Orden.model_validate_json(f["orden"]),
            "arl": CertificadoARL.model_validate_json(f["arl"]) if f["arl"] else None,
            "correo": f["correo"], "pensionado": bool(f["pensionado"]),
            "pagos_anteriores": json.loads(f["pagos_anteriores"]), "origen": f["origen"], "creado": f["creado"]}


def contratos() -> list[dict]:
    with _db() as con:
        ids = [f[0] for f in con.execute("SELECT id FROM contratos ORDER BY id")]
    return [contrato(i) for i in ids]


def agregar_cobro(cid: str, periodo: str, valor: int | None, hilo: str | None, estado: str) -> None:
    with _db() as con:
        con.execute("INSERT INTO cobros (contrato_id, periodo, valor, hilo, estado, creado) VALUES (?,?,?,?,?,?)",
                    (cid, periodo, valor, hilo, estado, datetime.now().isoformat(timespec="seconds")))


def actualizar_estado(hilo: str, estado: str) -> None:
    with _db() as con:
        con.execute("UPDATE cobros SET estado = ? WHERE hilo = ?", (estado, hilo))


def cobros(cid: str) -> list[dict]:
    with _db() as con:
        return [dict(f) for f in con.execute("SELECT * FROM cobros WHERE contrato_id = ? ORDER BY id", (cid,))]


def contrato_de_hilo(hilo: str) -> str | None:
    with _db() as con:
        f = con.execute("SELECT contrato_id FROM cobros WHERE hilo = ?", (hilo,)).fetchone()
    return f[0] if f else None


def pagos_previos(cid: str) -> list[int]:
    """Lo cobrado antes de CobroListo más los cobros que ya llegaron a la supervisora."""
    c = contrato(cid)
    return c["pagos_anteriores"] + [k["valor"] for k in cobros(cid) if k["estado"] in ESTADOS_PAGADOS and k["valor"]]


def proximo_periodo(cid: str) -> str:
    """El primer mes de la orden que todavía no se ha cobrado."""
    c = contrato(cid)
    periodos = reglas.periodos_de(c["orden"])
    hechos = len(pagos_previos(cid))
    return periodos[min(hechos, len(periodos) - 1)]


def propuesta(cid: str, periodo: str) -> dict:
    """Lo que el agente propone para el cobro: tipo de pago, valor y si lleva informe (el contratista confirma)."""
    c = contrato(cid)
    o, previos = c["orden"], pagos_previos(cid)
    meses = len(reglas.periodos_de(o))
    restantes = max(meses - len(previos), 1)
    pago = reglas.tipo_pago(o, Cobro(periodo=periodo, pagos_previos=previos))
    saldo = o.valor_total - sum(previos)
    valor = pago.valor if pago.clase != "parcial" else reglas.mround(saldo / restantes, 1000)
    return {"clase": pago.clase, "numero": pago.numero, "valor": valor, "saldo": saldo,
            "informe": reglas.lleva_informe(o, reglas.TipoPago(pago.clase, pago.numero, valor, saldo))}


def expediente(cid: str, planilla: Planilla, periodo: str, valor: int | None, temas: list[str],
               solicitud: str = "") -> Expediente:
    """Arma el expediente del cobro con lo que el agente recuerda y lo nuevo del mes."""
    c = contrato(cid)
    pago = reglas.tipo_pago(c["orden"], Cobro(periodo=periodo, pagos_previos=pagos_previos(cid)))
    return Expediente(caso_id=cid, orden=c["orden"], planilla=planilla, arl=c["arl"],
                      cobro=Cobro(periodo=periodo, correo=c["correo"], pensionado=c["pensionado"],
                                  pagos_previos=pagos_previos(cid),
                                  valor_solicitado=valor if pago.clase == "parcial" else None,
                                  temas=temas, solicitud=solicitud))


def periodo_hoy() -> str:
    return fecha_a_periodo(datetime.now().date())
