"""Interfaz web del agente: elegir un expediente sintético, ver qué decidió y aprobar o corregir antes del envío.

    uvicorn cobro.web:app --host 0.0.0.0 --port 8000

Acceso con usuario y contraseña (APP_USER y APP_PASSWORD en .env). Sin contraseña configurada, no atiende.
Solo trabaja con los expedientes sintéticos de casos/expedientes: no recibe documentos reales.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import anyio
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

from cobro import casos, grafo, reglas, sinteticos
from cobro.formatos.word import dependencia
from cobro.grafo import Command
from cobro.modelos import Expediente

PLANTILLAS = Jinja2Templates(directory=str(Path(__file__).parent / "plantillas_web"))
seguridad = HTTPBasic()


def autenticado(cred: HTTPBasicCredentials = Depends(seguridad)) -> str:
    usuario, clave = os.environ.get("APP_USER", ""), os.environ.get("APP_PASSWORD", "")
    if not clave:
        raise HTTPException(503, "Falta configurar APP_USER y APP_PASSWORD en .env")
    ok = secrets.compare_digest(cred.username.encode(), usuario.encode()) & \
        secrets.compare_digest(cred.password.encode(), clave.encode())
    if not ok:
        raise HTTPException(401, "Usuario o contraseña incorrectos", headers={"WWW-Authenticate": "Basic"})
    return cred.username


app = FastAPI(title="Agente de cobro de contratistas", docs_url=None, redoc_url=None, openapi_url=None)
_candado = threading.Lock()   # SQLite y LibreOffice: una ejecución del grafo a la vez
_agente = None


def agente():
    global _agente
    if _agente is None:
        _agente = grafo.construir(grafo.checkpointer())
    return _agente


def _ejecuciones() -> Path:
    return grafo.DATOS / "ejecuciones"


def _hilo_valido(hilo: str) -> str:
    if not re.fullmatch(r"[A-Z]\d{2}-\d{8}-\d{6}", hilo):
        raise HTTPException(404)
    return hilo


def _carpeta(hilo: str, grupo: str) -> Path:
    """entrada/<caso> (lo que escribe sinteticos.generar), paquete/ y paquete/editables/."""
    base = _ejecuciones() / hilo
    return {"entrada": base / "entrada" / hilo[:3], "paquete": base / "paquete",
            "editables": base / "paquete" / "editables"}[grupo]


def _casos() -> list[dict]:
    lista = []
    for ruta in casos.todos():
        datos = casos.leer_yaml(ruta)
        lista.append({"id": datos["caso_id"], "tipo": datos.get("tipo", ""), "descripcion": datos.get("descripcion", ""),
                      "orden": f"{datos['orden']['tipo']} {datos['orden']['numero']}-{datos['orden']['anio']}",
                      "periodo": datos["cobro"]["periodo"]})
    return lista


def _recientes(n: int = 12) -> list[dict]:
    carpeta = _ejecuciones()
    if not carpeta.exists():
        return []
    filas = []
    for d in sorted(carpeta.iterdir(), reverse=True)[:n]:
        valores = agente().get_state({"configurable": {"thread_id": d.name}}).values
        filas.append({"hilo": d.name, "caso": valores.get("caso_id", ""), "ruta": valores.get("ruta", ""),
                      "estado": valores.get("estado", "")})
    return filas


@app.get("/salud")
def salud() -> dict:
    return {"ok": True}


# Ícono propio, público (el navegador lo pide sin credenciales). Sin él, Safari conserva el
# ícono de otro sitio del mismo servidor que vio cuando el nginx compartido perdió conf.d.
_ESTATICOS = Path(__file__).parent / "estaticos"
_ICONOS = {"favicon.ico": "image/x-icon", "favicon.svg": "image/svg+xml", "apple-touch-icon.png": "image/png"}


def _ruta_icono(nombre: str, tipo: str) -> None:
    def servir() -> FileResponse:
        return FileResponse(_ESTATICOS / nombre, media_type=tipo, headers={"Cache-Control": "public, max-age=86400"})
    app.add_api_route(f"/{nombre}", servir, methods=["GET"], include_in_schema=False)


for _nombre, _tipo in _ICONOS.items():
    _ruta_icono(_nombre, _tipo)


@app.get("/", response_class=HTMLResponse)
def inicio(request: Request, _: str = Depends(autenticado)):
    return PLANTILLAS.TemplateResponse(request, "inicio.html", {
        "casos": _casos(), "recientes": _recientes(), "supervisor": dependencia()["supervisor"],
        "modo_llm": os.environ.get("MODO_LLM", "grabado")})


@app.post("/procesar/{caso_id}")
def procesar(caso_id: str, _: str = Depends(autenticado)):
    ruta = casos.CARPETA / f"{caso_id}.yaml"
    if not re.fullmatch(r"[A-Z]\d{2}", caso_id) or not ruta.exists():
        raise HTTPException(404, "Caso no encontrado")
    hilo = f"{caso_id}-{datetime.now():%Y%m%d-%H%M%S}"
    carpeta = _ejecuciones() / hilo
    exp, _esperado = casos.cargar(ruta)
    with _candado:
        archivos = sinteticos.generar(ruta, carpeta / "entrada")
        agente().invoke(grafo.estado_inicial(exp, archivos, carpeta / "paquete"),
                        {"configurable": {"thread_id": hilo}})
    return RedirectResponse(f"/ejecucion/{hilo}", status_code=303)


@app.get("/ejecucion/{hilo}", response_class=HTMLResponse)
def ejecucion(request: Request, hilo: str, _: str = Depends(autenticado)):
    hilo = _hilo_valido(hilo)
    snap = agente().get_state({"configurable": {"thread_id": hilo}})
    s = snap.values
    if not s:
        raise HTTPException(404, "Ejecución no encontrada")
    pausas = [i.value for t in snap.tasks for i in t.interrupts]
    exp = Expediente.model_validate(s["expediente"])
    calc = reglas.calcular(exp)
    _, esperado = casos.cargar(casos.CARPETA / f"{exp.caso_id}.yaml")
    entrada = sorted(p.name for p in _carpeta(hilo, "entrada").glob("*.pdf"))
    envio = None   # el correo simulado que quedó en la bandeja de salida, si ya se aprobó
    for paso in s.get("traza", []):
        if paso.get("bandeja"):
            archivo = grafo.DATOS / "bandeja_salida" / Path(paso["bandeja"]).name
            if archivo.is_file():
                envio = json.loads(archivo.read_text(encoding="utf-8"))
                envio["adjuntos"] = [Path(a).name for a in envio.get("adjuntos", [])]
    return PLANTILLAS.TemplateResponse(request, "ejecucion.html", {
        "hilo": hilo, "s": s, "exp": exp, "calc": calc, "aportes": asdict(calc.aportes), "pago": asdict(calc.pago),
        "pausa": pausas[0] if pausas else None, "entrada": entrada, "envio": envio,
        "esperado": json.dumps(esperado, ensure_ascii=False, indent=2, default=str) if esperado else "",
        "obligaciones": exp.orden.obligaciones})


@app.post("/ejecucion/{hilo}/decision")
async def decision(request: Request, hilo: str, usuario: str = Depends(autenticado)):
    hilo = _hilo_valido(hilo)
    form = await request.form()
    accion = form.get("accion")
    if accion not in ("aprobar", "editar", "rechazar", "descartar"):
        raise HTTPException(400, "Acción no válida")
    resp: dict = {"accion": accion, "usuario": usuario, "hora": datetime.now().isoformat(timespec="seconds")}
    if form.get("motivo"):
        resp["motivo"] = str(form["motivo"])[:500]
    if accion == "editar":
        if "borrador" in form:
            resp["borrador"] = str(form["borrador"])[:10_000]
        else:
            n = int(form.get("n_obligaciones", 0))
            resp["actividades"] = [[l.strip() for l in str(form.get(f"obl_{i}", "")).splitlines() if l.strip()]
                                   or ["Sin actividades reportadas para esta obligación en el periodo (por revisar)."]
                                   for i in range(n)]

    def _reanudar():
        with _candado:
            agente().invoke(Command(resume=resp), {"configurable": {"thread_id": hilo}})
    await anyio.to_thread.run_sync(_reanudar)
    return RedirectResponse(f"/ejecucion/{hilo}", status_code=303)


@app.get("/archivo/{hilo}/{grupo}/{nombre}")
def archivo(hilo: str, grupo: str, nombre: str, _: str = Depends(autenticado)):
    hilo = _hilo_valido(hilo)
    if grupo not in ("entrada", "paquete", "editables"):
        raise HTTPException(404)
    base = _carpeta(hilo, grupo)
    ruta = (base / nombre).resolve()
    if base.resolve() not in ruta.parents or not ruta.is_file():
        raise HTTPException(404)
    return FileResponse(ruta, filename=ruta.name,
                        content_disposition_type="inline" if ruta.suffix == ".pdf" else "attachment")
