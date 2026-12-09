"""El agente como grafo de LangGraph, con la aprobación humana como pausa (interrupt) y estado en SQLite.

    validar ──┬─ rechazo  → responder_rechazo → FIN
              ├─ devolver → redactar_devolucion → aprobar_devolucion ⏸ → enviar_devolucion | descartar
              └─ paquete  → redactar_actividades → armar_documentos → aprobar_paquete ⏸
                                                        ▲                    │ aprobar → enviar_supervisora
                                                        └──── editar ────────┤ rechazar → descartar

Reglas de seguridad (la «trifecta letal»):
- La única acción hacia afuera es «enviar», y solo después de que una persona aprueba.
- El destinatario del paquete sale de config/dependencia.yaml, nunca del expediente ni del modelo.
- La devolución solo va a un correo @unal.edu.co; si no lo hay, queda para envío manual.
- El envío es simulado: se escribe en datos/bandeja_salida/. Conectar un correo real es una decisión del grupo.
"""

from __future__ import annotations

import json
import operator
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from cobro import actividades, llm, paquete, reglas
from cobro.formatos.word import dependencia
from cobro.modelos import Expediente
from cobro.validar import ruta, validar

RAIZ = Path(__file__).resolve().parents[2]
DATOS = Path(os.environ.get("CARPETA_DATOS", RAIZ / "datos"))


class Estado(TypedDict, total=False):
    caso_id: str
    expediente: dict            # Expediente.model_dump(mode="json")
    archivos: dict[str, str]    # planilla y certificado ARL en PDF
    carpeta: str                # donde se escriben los documentos de esta ejecución
    hallazgos: list[dict]
    ruta: str                   # rechazo | devolver | paquete
    asignacion: dict            # actividades por obligación
    registro_llm: dict
    resumen: dict
    borrador: str
    decision: dict
    estado: str                 # esperando_aprobacion | enviado | devuelto | rechazado | descartado
    traza: Annotated[list[dict], operator.add]


def _paso(nodo: str, **detalle: Any) -> dict:
    return {"traza": [{"nodo": nodo, "hora": datetime.now().isoformat(timespec="seconds"), **detalle}]}


def _exp(s: Estado) -> Expediente:
    return Expediente.model_validate(s["expediente"])


def _bandeja(tipo: str, s: Estado, para: str, asunto: str, cuerpo: str, adjuntos: list[str]) -> Path:
    carpeta = DATOS / "bandeja_salida"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{datetime.now():%Y%m%d-%H%M%S}_{s['caso_id']}_{tipo}.json"
    destino.write_text(json.dumps({"para": para, "asunto": asunto, "cuerpo": cuerpo, "adjuntos": adjuntos,
                                   "simulado": True}, ensure_ascii=False, indent=2), encoding="utf-8")
    return destino


# ── nodos ──────────────────────────────────────────────────────────────────────

def n_validar(s: Estado) -> dict:
    hallazgos = validar(_exp(s))
    camino = ruta(hallazgos)
    return {"hallazgos": [h.dict() for h in hallazgos], "ruta": camino} | _paso(
        "validar", ruta=camino, codigos=[h.codigo for h in hallazgos])


def n_responder_rechazo(s: Estado) -> dict:
    motivos = [h["mensaje"] for h in s["hallazgos"] if h["severidad"] == "rechazo"]
    texto = ("No se arma el paquete. " + " ".join(motivos) +
             " El agente solo arma paquetes de cobro de contratistas; este pedido lo atiende una persona.")
    return {"estado": "rechazado", "resumen": {"respuesta": texto}} | _paso("responder_rechazo")


def n_redactar_devolucion(s: Estado) -> dict:
    from cobro.validar import Hallazgo
    texto = paquete.borrador_devolucion(_exp(s), [Hallazgo(**h) for h in s["hallazgos"]])
    return {"borrador": texto} | _paso("redactar_devolucion", fuente="plantilla")


def n_aprobar_devolucion(s: Estado) -> dict:
    exp = _exp(s)
    decision = interrupt({"tipo": "devolucion", "borrador": s["borrador"],
                          "para": reglas.correo_valido(exp.cobro.correo) or "(sin correo @unal.edu.co: envío manual)",
                          "opciones": ["aprobar", "editar", "descartar"]})
    cambios = {"decision": decision} | _paso("aprobar_devolucion", accion=decision.get("accion"))
    if decision.get("accion") == "editar" and decision.get("borrador"):
        cambios["borrador"] = decision["borrador"]
    return cambios


def n_enviar_devolucion(s: Estado) -> dict:
    exp = _exp(s)
    para = reglas.correo_valido(exp.cobro.correo)
    if not para:
        return {"estado": "devuelto"} | _paso("enviar_devolucion", enviado=False, motivo="sin correo institucional")
    salida = _bandeja("devolucion", s, para, s["borrador"].splitlines()[0].removeprefix("Asunto: "),
                      s["borrador"], [])
    return {"estado": "devuelto"} | _paso("enviar_devolucion", enviado=True, bandeja=salida.name)


def n_redactar_actividades(s: Estado) -> dict:
    exp = _exp(s)
    calc = reglas.calcular(exp)
    if "informe" not in calc.anexos:  # en un pago parcial no va informe: no se gasta una llamada
        asig = actividades.asignar(exp.orden.obligaciones, exp.cobro.temas)
        registro = {"fuente": "reglas", "modo": "no_aplica", "costo_usd": 0.0,
                    "nota": "pago parcial: no lleva informe de actividades"}
    else:
        asig, registro = llm.redactar(exp.orden.obligaciones, exp.cobro.temas)
    return {"asignacion": {"por_obligacion": asig.por_obligacion, "indice_de_tema": asig.indice_de_tema,
                           "fuente": asig.fuente}, "registro_llm": registro} | _paso(
        "redactar_actividades", fuente=asig.fuente, modo=registro.get("modo"), costo_usd=registro.get("costo_usd", 0.0))


def n_armar_documentos(s: Estado) -> dict:
    exp = _exp(s)
    asig = actividades.Asignacion(**s["asignacion"])
    carpeta = Path(s["carpeta"])
    resumen = paquete.generar_documentos(exp, carpeta, {k: Path(v) for k, v in s["archivos"].items()}, asig)
    resumen |= {"caso_id": exp.caso_id, "ruta": s["ruta"], "hallazgos": s["hallazgos"],
                "llm": s.get("registro_llm", {})}
    (carpeta / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2, default=str),
                                          encoding="utf-8")
    return {"resumen": resumen, "estado": "esperando_aprobacion"} | _paso(
        "armar_documentos", pdf_1=resumen["pdf_1"], paginas=resumen["pdf_1_paginas"], pdf_2=resumen["pdf_2"])


def n_aprobar_paquete(s: Estado) -> dict:
    r = s["resumen"]
    decision = interrupt({
        "tipo": "paquete", "para": dependencia()["supervisor"]["correo"],
        "pdf_1": r["pdf_1"], "pdf_2": r["pdf_2"], "contenido": r["pdf_1_contenido"],
        "alertas": [h for h in s["hallazgos"] if h["severidad"] == "alerta"],
        "actividades": s["asignacion"]["por_obligacion"] if "informe" in r["pdf_1_contenido"] else [],
        "opciones": ["aprobar", "editar", "rechazar"],
    })
    cambios = {"decision": decision} | _paso("aprobar_paquete", accion=decision.get("accion"))
    if decision.get("accion") == "editar" and decision.get("actividades"):
        cambios["asignacion"] = s["asignacion"] | {"por_obligacion": decision["actividades"], "fuente": "humano"}
    return cambios


def n_enviar_supervisora(s: Estado) -> dict:
    exp, r = _exp(s), s["resumen"]
    o, c = exp.orden, exp.cobro
    sup = dependencia()["supervisor"]
    cuerpo = (f"Buen día:\n\nAdjunto los documentos para el cobro {r['pago']['clase']} de la orden "
              f"{o.tipo} {o.numero} de {o.anio} ({c.periodo}): el paquete ({', '.join(r['pdf_1_contenido'])}) "
              "y la constancia de cumplimiento para su firma.\n\nCordialmente,\nApoyo administrativo")
    carpeta = Path(s["carpeta"])
    salida = _bandeja("paquete", s, sup["correo"], f"Cobro {o.tipo} {o.numero}-{o.anio} · {c.periodo}", cuerpo,
                      [str(carpeta / r["pdf_1"]), str(carpeta / r["pdf_2"])])
    return {"estado": "enviado"} | _paso("enviar_supervisora", para=sup["correo"], bandeja=salida.name)


def n_descartar(s: Estado) -> dict:
    motivo = (s.get("decision") or {}).get("motivo", "")
    return {"estado": "descartado"} | _paso("descartar", motivo=motivo)


# ── aristas ────────────────────────────────────────────────────────────────────

def tras_validar(s: Estado) -> str:
    return {"rechazo": "responder_rechazo", "devolver": "redactar_devolucion"}.get(s["ruta"], "redactar_actividades")


def tras_aprobar_paquete(s: Estado) -> str:
    return {"aprobar": "enviar_supervisora", "editar": "armar_documentos"}.get(s["decision"].get("accion"), "descartar")


def tras_aprobar_devolucion(s: Estado) -> str:
    return "descartar" if s["decision"].get("accion") == "descartar" else "enviar_devolucion"


def construir(checkpointer=None):
    g = StateGraph(Estado)
    for nombre, fn in [("validar", n_validar), ("responder_rechazo", n_responder_rechazo),
                       ("redactar_devolucion", n_redactar_devolucion), ("aprobar_devolucion", n_aprobar_devolucion),
                       ("enviar_devolucion", n_enviar_devolucion), ("redactar_actividades", n_redactar_actividades),
                       ("armar_documentos", n_armar_documentos), ("aprobar_paquete", n_aprobar_paquete),
                       ("enviar_supervisora", n_enviar_supervisora), ("descartar", n_descartar)]:
        g.add_node(nombre, fn)
    g.add_edge(START, "validar")
    g.add_conditional_edges("validar", tras_validar, ["responder_rechazo", "redactar_devolucion", "redactar_actividades"])
    g.add_edge("responder_rechazo", END)
    g.add_edge("redactar_devolucion", "aprobar_devolucion")
    g.add_conditional_edges("aprobar_devolucion", tras_aprobar_devolucion, ["enviar_devolucion", "descartar"])
    g.add_edge("enviar_devolucion", END)
    g.add_edge("redactar_actividades", "armar_documentos")
    g.add_edge("armar_documentos", "aprobar_paquete")
    g.add_conditional_edges("aprobar_paquete", tras_aprobar_paquete, ["enviar_supervisora", "armar_documentos", "descartar"])
    g.add_edge("enviar_supervisora", END)
    g.add_edge("descartar", END)
    return g.compile(checkpointer=checkpointer)


def checkpointer(ruta_db: Path | None = None) -> SqliteSaver:
    ruta_db = ruta_db or DATOS / "checkpoints.sqlite"
    ruta_db.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(ruta_db), check_same_thread=False))


def estado_inicial(exp: Expediente, archivos: dict[str, Path], carpeta: Path) -> Estado:
    carpeta.mkdir(parents=True, exist_ok=True)
    return {"caso_id": exp.caso_id, "expediente": exp.model_dump(mode="json"),
            "archivos": {k: str(v) for k, v in archivos.items() if k in ("planilla", "arl")},
            "carpeta": str(carpeta), "traza": []}


def pausa(resultado: dict) -> dict | None:
    """Lo que el grafo le pregunta a la persona, si quedó en pausa."""
    i = resultado.get("__interrupt__")
    return i[0].value if i else None


__all__ = ["construir", "checkpointer", "estado_inicial", "pausa", "Command"]
