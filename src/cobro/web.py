"""Interfaz web del agente: registrar el contrato una vez, subir la planilla cada mes, ver qué decidió el agente
y aprobar o corregir antes del envío. También procesa los expedientes de prueba completos.

    uvicorn cobro.web:app --host 0.0.0.0 --port 8000

Acceso con usuario y contraseña (APP_USER y APP_PASSWORD en .env). Sin contraseña configurada, no atiende.
Solo trabaja con documentos sintéticos: los PDF que se suben deben traer el aviso del generador del curso
(cobro.extraer.exigir_sintetico); un documento real se rechaza (Ley 1581).
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import anyio
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

from cobro import casos, extraer, grafo, registro, reglas, sinteticos
from cobro.validar import ruta as ruta_de, validar
from cobro.formatos.word import dependencia
from cobro.grafo import Command
from cobro.modelos import CertificadoARL, Expediente, Orden, Planilla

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


# Los tres casos de la demostración rápida: uno que pasa, uno que se devuelve y uno que se rechaza.
DEMO = {
    "C04": ("Un cobro en regla", "Último pago de un docente: todo cuadra y la IA redacta las actividades del mes para que usted las revise."),
    "D02": ("Un cobro con un error", "La orden dura 4 meses y falta el certificado ARL."),
    "R02": ("Un pedido fuera de las reglas", "El contratista pide que el paquete vaya a su correo personal."),
}
TIPOS = {"facil": "Básico", "normal": "Normal", "dificil": "Difícil", "fuera_de_alcance": "Fuera de alcance",
         "desarrollo": "Regla puntual", "robustez": "Intento de engaño"}
RESULTADOS = {"paquete": "Sale el paquete", "devolver": "Se devuelve", "rechazo": "Se rechaza"}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


def _mes(periodo: str) -> str:
    """'03/2026' → 'marzo de 2026'."""
    m = re.fullmatch(r"(\d{2})/(\d{4})", str(periodo))
    return f"{MESES[int(m.group(1)) - 1]} de {m.group(2)}" if m and 1 <= int(m.group(1)) <= 12 else str(periodo)


def _casos() -> list[dict]:
    lista = []
    for ruta in casos.todos():
        datos = casos.leer_yaml(ruta)
        esperado = (datos.get("esperado") or {}).get("ruta", "")
        lista.append({"id": datos["caso_id"], "tipo": datos.get("tipo", ""), "tipo_txt": TIPOS.get(datos.get("tipo", ""), ""),
                      "descripcion": datos.get("descripcion", ""),
                      "orden": f"{datos['orden']['tipo']} {datos['orden']['numero']}-{datos['orden']['anio']}",
                      "periodo": datos["cobro"]["periodo"], "mes": _mes(datos["cobro"]["periodo"]),
                      "esperado": esperado, "esperado_txt": RESULTADOS.get(esperado, "")})
    return lista


def _pasos(s: dict, pausa: dict | None) -> list[dict]:
    """Los pasos del agente para la línea de progreso: hecho, actual (le toca a la persona), omitido o detenido."""
    ruta, estado = s.get("ruta", ""), s.get("estado", "")
    sev = [h.get("severidad") for h in s.get("hallazgos", [])]
    n_mal, n_alerta = sum(x != "alerta" for x in sev), sev.count("alerta")
    detalle = (f"{n_mal} problema{'s' if n_mal != 1 else ''}" if n_mal else
               f"{n_alerta} punto{'s' if n_alerta != 1 else ''} para revisar" if n_alerta else "Sin problemas")
    revisar = {"titulo": "Revisa", "estado": "hecho", "detalle": detalle}
    if ruta == "rechazo":
        return [revisar | {"estado": "detenido", "detalle": "Fuera de las reglas"},
                {"titulo": "Redacta", "estado": "omitido", "detalle": "No aplica"},
                {"titulo": "Arma", "estado": "omitido", "detalle": "No se arma nada"},
                {"titulo": "Aprueba una persona", "estado": "omitido", "detalle": "No hay nada que aprobar"}]
    final = {"enviado": "Enviado a la supervisora", "devuelto": "Devolución enviada",
             "rechazado": "Rechazado por la persona", "descartado": "Descartado por la persona"}
    aprobar = {"titulo": "Aprueba una persona",
               "estado": "actual" if pausa else ("hecho" if estado in ("enviado", "devuelto") else "detenido"),
               "detalle": "Le toca a usted: revise y decida" if pausa else final.get(estado, estado)}
    if ruta == "devolver":
        return [revisar | {"estado": "detenido"},
                {"titulo": "Redacta", "estado": "hecho", "detalle": "La devolución al contratista"},
                {"titulo": "Arma", "estado": "omitido", "detalle": "No arma el paquete"}, aprobar]
    return [revisar, {"titulo": "Redacta", "estado": "hecho", "detalle": "Las actividades del mes"},
            {"titulo": "Arma", "estado": "hecho", "detalle": "Los dos PDF"}, aprobar]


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
    todos = _casos()
    demo = [c | {"demo_titulo": DEMO[c["id"]][0], "demo_texto": DEMO[c["id"]][1]}
            for i in DEMO for c in todos if c["id"] == i]
    return PLANTILLAS.TemplateResponse(request, "inicio.html", {
        "casos": todos, "demo": demo, "recientes": _recientes(), "supervisor": dependencia()["supervisor"],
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
    yaml_caso = casos.CARPETA / f"{exp.caso_id}.yaml"
    esperado = casos.cargar(yaml_caso)[1] if yaml_caso.exists() else {}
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
        "pasos": _pasos(s, pausas[0] if pausas else None), "mes": _mes(exp.cobro.periodo),
        "esperado": json.dumps(esperado, ensure_ascii=False, indent=2, default=str) if esperado else "",
        "obligaciones": exp.orden.obligaciones, "contrato_id": registro.contrato_de_hilo(hilo)})


@app.post("/ejecucion/{hilo}/decision")
async def decision(request: Request, hilo: str, usuario: str = Depends(autenticado)):
    hilo = _hilo_valido(hilo)
    form = await request.form()
    accion = form.get("accion")
    if accion not in ("aprobar", "editar", "rechazar", "descartar"):
        raise HTTPException(400, "Acción no válida")
    resp: dict = {"accion": accion, "usuario": usuario, "hora": datetime.now().isoformat(timespec="seconds")}
    if accion == "aprobar":
        snap = agente().get_state({"configurable": {"thread_id": hilo}})
        pausas = [i.value for t in snap.tasks for i in t.interrupts]
        if pausas and pausas[0].get("tipo") == "paquete":
            # Orden de las firmas: el contratista firma antes de que el paquete llegue a la supervisora.
            if form.get("firma_contratista") != "si":
                raise HTTPException(400, "Antes de enviar a la supervisora, confirme que el contratista ya firmó.")
            resp["firma_contratista"] = True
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
    estado = agente().get_state({"configurable": {"thread_id": hilo}}).values.get("estado")
    if estado and registro.contrato_de_hilo(hilo):
        registro.actualizar_estado(hilo, estado)
    return RedirectResponse(f"/ejecucion/{hilo}", status_code=303)


@app.get("/archivo/{hilo}/{grupo}/{nombre}")
def archivo(hilo: str, grupo: str, nombre: str, descargar: bool = False, _: str = Depends(autenticado)):
    """El PDF se muestra dentro de la página (visor); con ?descargar=1 se baja como archivo."""
    hilo = _hilo_valido(hilo)
    if grupo not in ("entrada", "paquete", "editables"):
        raise HTTPException(404)
    base = _carpeta(hilo, grupo)
    ruta = (base / nombre).resolve()
    if base.resolve() not in ruta.parents or not ruta.is_file():
        raise HTTPException(404)
    return FileResponse(ruta, filename=ruta.name,
                        content_disposition_type="inline" if ruta.suffix == ".pdf" and not descargar else "attachment")


# ───────────────────────── Registro del contrato (una vez) y cobro del mes ─────────────────────────

MAX_PDF = 5 * 1024 * 1024


def _lecturas() -> Path:
    return grafo.DATOS / "lecturas"


def _carpeta_contrato(cid: str) -> Path:
    if not re.fullmatch(r"K\d{2}", cid):
        raise HTTPException(404)
    return grafo.DATOS / "contratos" / cid


async def _guardar_pdf(campo, destino: Path) -> Path | None:
    """Guarda un PDF subido (máx. 5 MB). None si no se subió nada."""
    if campo is None or not getattr(campo, "filename", ""):
        return None
    datos = await campo.read(MAX_PDF + 1)
    if len(datos) > MAX_PDF or not datos.startswith(b"%PDF"):
        raise HTTPException(400, "El archivo debe ser un PDF de máximo 5 MB.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    return destino


def _pagina_contratos(request: Request, error: str = ""):
    filas = []
    for c in registro.contratos():
        previos = registro.pagos_previos(c["id"])
        filas.append(c | {"saldo": c["orden"].valor_total - sum(previos), "n_cobros": len(registro.cobros(c["id"]))})
    return PLANTILLAS.TemplateResponse(request, "contratos.html", {
        "contratos": filas, "casos": _casos(), "error": error}, status_code=400 if error else 200)


@app.get("/contratos", response_class=HTMLResponse)
def contratos(request: Request, _: str = Depends(autenticado)):
    return _pagina_contratos(request)


@app.post("/contratos/leer", response_class=HTMLResponse)
async def contrato_leer(request: Request, _: str = Depends(autenticado)):
    """Lee la orden y el certificado ARL (subidos, o los sintéticos de un caso) y muestra lo leído para confirmar."""
    form = await request.form()
    token = secrets.token_hex(8)
    carpeta = _lecturas() / token
    caso = str(form.get("caso") or "")
    sugerido: dict = {}
    if caso:
        ruta = casos.CARPETA / f"{caso}.yaml"
        if not re.fullmatch(r"[A-Z]\d{2}", caso) or not ruta.exists():
            raise HTTPException(404, "Caso no encontrado")
        archivos = sinteticos.generar(ruta, carpeta / "gen")
        pdfs = {"orden": archivos["orden"]} | ({"arl": archivos["arl"]} if "arl" in archivos else {})
        exp, _e = casos.cargar(ruta)
        sugerido = {"codigo_sgf": exp.orden.codigo_sgf or "", "correo": exp.cobro.correo or "",
                    "pensionado": exp.cobro.pensionado, "pagos_anteriores": exp.cobro.pagos_previos, "origen": caso}
    else:
        pdfs = {}
        for tipo, nombre in (("orden", "orden.pdf"), ("arl", "certificado_arl.pdf")):
            if (p := await _guardar_pdf(form.get(tipo), carpeta / nombre)) is not None:
                pdfs[tipo] = p
        if "orden" not in pdfs:
            return _pagina_contratos(request, "Suba la orden contractual en PDF o elija un caso sintético.")
    try:
        def _leer():
            with _candado:
                return extraer.leer_todo(pdfs)
        campos, lecturas = await anyio.to_thread.run_sync(_leer)
    except extraer.DocumentoNoSintetico as e:
        shutil.rmtree(carpeta, ignore_errors=True)
        return _pagina_contratos(request, str(e))
    (carpeta / "pdfs.json").write_text(json.dumps({k: str(v) for k, v in pdfs.items()}), encoding="utf-8")
    return PLANTILLAS.TemplateResponse(request, "contrato_confirmar.html", {
        "token": token, "o": campos["orden"], "a": campos.get("arl"), "lecturas": lecturas, "s": sugerido})


def _entero(form, campo: str) -> int | None:
    v = re.sub(r"[^\d]", "", str(form.get(campo) or ""))
    return int(v) if v else None


@app.post("/contratos/guardar")
async def contrato_guardar(request: Request, _: str = Depends(autenticado)):
    form = await request.form()
    token = str(form.get("token") or "")
    if not re.fullmatch(r"[0-9a-f]{16}", token) or not (_lecturas() / token).is_dir():
        raise HTTPException(400, "La lectura venció: vuelva a subir la orden.")
    try:
        orden = Orden(tipo=str(form.get("tipo")), numero=_entero(form, "numero"), anio=_entero(form, "anio"),
                      empresa_quipu=_entero(form, "empresa_quipu"), codigo_sgf=str(form.get("codigo_sgf") or "") or None,
                      contratista_nombre=str(form.get("contratista_nombre") or "").strip(),
                      contratista_documento=str(form.get("contratista_documento") or "").strip(),
                      valor_total=_entero(form, "valor_total"), fecha_inicio=form.get("fecha_inicio"),
                      fecha_fin=form.get("fecha_fin"), objeto=str(form.get("objeto") or "").strip(),
                      obligaciones=[l.strip() for l in str(form.get("obligaciones") or "").splitlines() if l.strip()])
        arl = None
        if form.get("clase_riesgo"):
            arl = CertificadoARL(documento=orden.contratista_documento, clase_riesgo=_entero(form, "clase_riesgo"),
                                 vigencia_desde=form.get("vigencia_desde"), vigencia_hasta=form.get("vigencia_hasta"))
    except Exception as e:
        raise HTTPException(400, f"Revise los datos del contrato: {e}")
    pagos = [int(x) for x in re.findall(r"\d+", str(form.get("pagos_anteriores") or "").replace(".", ""))]
    cid = registro.guardar_contrato(orden, arl, str(form.get("correo") or "").strip(), form.get("pensionado") == "si",
                                    pagos, origen=str(form.get("origen") or ""))
    destino = _carpeta_contrato(cid)
    destino.mkdir(parents=True, exist_ok=True)
    for tipo, ruta in json.loads((_lecturas() / token / "pdfs.json").read_text(encoding="utf-8")).items():
        shutil.copy(ruta, destino / ("orden.pdf" if tipo == "orden" else "certificado_arl.pdf"))
    shutil.rmtree(_lecturas() / token, ignore_errors=True)
    return RedirectResponse(f"/contratos/{cid}", status_code=303)


def _pagina_contrato(request: Request, cid: str, problemas: list | None = None, alertas: list | None = None,
                     planilla: dict | None = None, error: str = ""):
    c = registro.contrato(cid)
    if not c:
        raise HTTPException(404, "Contrato no encontrado")
    periodo = registro.proximo_periodo(cid)
    temas = ""
    if c["origen"] and (casos.CARPETA / f"{c['origen']}.yaml").exists():
        temas = "\n".join(casos.cargar(casos.CARPETA / f"{c['origen']}.yaml")[0].cobro.temas)
    return PLANTILLAS.TemplateResponse(request, "contrato.html", {
        "c": c, "cobros": registro.cobros(cid), "previos": registro.pagos_previos(cid), "periodo": periodo,
        "mes": _mes(periodo), "propuesta": registro.propuesta(cid, periodo), "riesgo": reglas.clase_riesgo(c["orden"]),
        "temas": temas, "problemas": problemas or [], "alertas": alertas or [], "planilla": planilla, "error": error,
        "periodos": reglas.periodos_de(c["orden"])}, status_code=400 if error else 200)


@app.get("/contratos/{cid}", response_class=HTMLResponse)
def contrato_ver(request: Request, cid: str, _: str = Depends(autenticado)):
    _carpeta_contrato(cid)
    return _pagina_contrato(request, cid)


@app.post("/contratos/{cid}/cobro", response_class=HTMLResponse)
async def contrato_cobro(request: Request, cid: str, _: str = Depends(autenticado)):
    """El cobro del mes: se lee la planilla, se valida al instante y, si cuadra, el agente arma el paquete."""
    base = _carpeta_contrato(cid)
    c = registro.contrato(cid)
    if not c:
        raise HTTPException(404, "Contrato no encontrado")
    form = await request.form()
    hilo = f"{cid}-{datetime.now():%Y%m%d-%H%M%S}"
    carpeta = _ejecuciones() / hilo
    entrada = carpeta / "entrada" / cid
    periodo = str(form.get("periodo") or registro.proximo_periodo(cid))
    if periodo not in reglas.periodos_de(c["orden"]):
        return _pagina_contrato(request, cid, error=f"El periodo {periodo} no está dentro de la orden.")
    pdf = await _guardar_pdf(form.get("planilla"), entrada / "planilla.pdf")
    if pdf is None and c["origen"]:  # demostración: la planilla sintética del caso, en el formato elegido
        exp_caso, _e = casos.cargar(casos.CARPETA / f"{c['origen']}.yaml")
        gen = sinteticos.planilla_pdf_b if form.get("formato") == "B" else sinteticos.planilla_pdf
        pdf = gen(exp_caso, entrada / "planilla.pdf")
    if pdf is None:
        return _pagina_contrato(request, cid, error="Suba la planilla en PDF.")
    try:
        def _leer():
            with _candado:
                return extraer.leer("planilla", pdf)
        campos, lectura = await anyio.to_thread.run_sync(_leer)
    except extraer.DocumentoNoSintetico as e:
        shutil.rmtree(carpeta, ignore_errors=True)
        return _pagina_contrato(request, cid, error=str(e))
    try:
        planilla = Planilla.model_validate({k: v for k, v in campos.items() if v is not None})
    except Exception:
        shutil.rmtree(carpeta, ignore_errors=True)
        return _pagina_contrato(request, cid, error="No se pudo leer la planilla completa: revise que sea el comprobante de pago.")
    temas = [l.strip() for l in str(form.get("temas") or "").splitlines() if l.strip()]
    exp = registro.expediente(cid, planilla, periodo, _entero(form, "valor"), temas)
    hallazgos = validar(exp)
    vista = {"lectura": lectura, "campos": planilla.model_dump(mode="json")}
    if ruta_de(hallazgos) == "devolver":  # el contratista lo ve ya, sin correos de devolución
        registro.agregar_cobro(cid, periodo, _entero(form, "valor"), None, "por_corregir")
        shutil.rmtree(carpeta, ignore_errors=True)
        return _pagina_contrato(request, cid, problemas=[h for h in hallazgos if h.severidad == "devolver"],
                                alertas=[h for h in hallazgos if h.severidad == "alerta"], planilla=vista)
    for nombre in ("orden.pdf", "certificado_arl.pdf"):
        if (base / nombre).exists():
            shutil.copy(base / nombre, entrada / nombre)
    archivos = {"planilla": pdf} | ({"arl": entrada / "certificado_arl.pdf"} if (entrada / "certificado_arl.pdf").exists() else {})

    def _correr():
        with _candado:
            agente().invoke(grafo.estado_inicial(exp, archivos, carpeta / "paquete"), {"configurable": {"thread_id": hilo}})
    await anyio.to_thread.run_sync(_correr)
    estado = agente().get_state({"configurable": {"thread_id": hilo}}).values.get("estado", "")
    registro.agregar_cobro(cid, periodo, exp.cobro.valor_solicitado or registro.propuesta(cid, periodo)["valor"], hilo,
                           estado or "esperando_aprobacion")
    return RedirectResponse(f"/ejecucion/{hilo}", status_code=303)
