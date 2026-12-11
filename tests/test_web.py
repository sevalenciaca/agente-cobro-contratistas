"""La interfaz web: acceso con contraseña, recorrido de un caso y archivos solo dentro de su carpeta."""

import re
import shutil

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from cobro import grafo, web

AUTH = ("revisor", "clave-de-prueba")


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_USER", AUTH[0])
    monkeypatch.setenv("APP_PASSWORD", AUTH[1])
    monkeypatch.setenv("MODO_LLM", "apagado")
    monkeypatch.setattr(grafo, "DATOS", tmp_path / "datos")
    monkeypatch.setattr(web, "_agente", grafo.construir(InMemorySaver()))
    return TestClient(web.app)


def test_salud_sin_clave(cliente):
    assert cliente.get("/salud").json() == {"ok": True}


@pytest.mark.parametrize("ruta,tipo", [("/favicon.ico", "image/x-icon"), ("/favicon.svg", "image/svg+xml"),
                                       ("/apple-touch-icon.png", "image/png")])
def test_icono_propio_sin_clave(cliente, ruta, tipo):
    r = cliente.get(ruta)
    assert r.status_code == 200 and r.headers["content-type"].startswith(tipo)


def test_sin_clave_no_entra(cliente):
    assert cliente.get("/").status_code == 401
    assert cliente.get("/", auth=("revisor", "otra")).status_code == 401


def test_sin_contrasena_configurada_no_atiende(cliente, monkeypatch):
    monkeypatch.delenv("APP_PASSWORD")
    assert cliente.get("/", auth=AUTH).status_code == 503


def test_inicio_lista_los_casos(cliente):
    r = cliente.get("/", auth=AUTH)
    assert r.status_code == 200 and "C01" in r.text and "Datos sintéticos" in r.text


def test_devolucion_de_punta_a_punta(cliente):
    r = cliente.post("/procesar/D01", auth=AUTH, follow_redirects=False)
    assert r.status_code == 303
    url = r.headers["location"]
    hilo = url.rsplit("/", 1)[1]
    pagina = cliente.get(url, auth=AUTH).text
    assert "Aprobar la devolución" in pagina and "V05" in pagina
    entrada = re.search(rf"/archivo/{hilo}/entrada/[\w.-]+\.pdf", pagina).group(0)
    assert cliente.get(entrada, auth=AUTH).headers["content-type"] == "application/pdf"
    # El PDF se muestra dentro de la página (visor) y con ?descargar=1 se baja como archivo
    assert "data-visor" in pagina and 'id="visor"' in pagina
    assert cliente.get(entrada, auth=AUTH).headers["content-disposition"].startswith("inline")
    assert cliente.get(entrada + "?descargar=1", auth=AUTH).headers["content-disposition"].startswith("attachment")
    r = cliente.post(f"{url}/decision", data={"accion": "descartar"}, auth=AUTH)
    assert "descartado" in r.text and "Aprobar la devolución" not in r.text


@pytest.mark.parametrize("ruta", ["/procesar/../../etc", "/procesar/Z99", "/ejecucion/x", "/archivo/C01-20260101-000000/otro/a.pdf",
                                  "/archivo/C01-20260101-000000/entrada/..%2F..%2Fsecreto.pdf"])
def test_rutas_inventadas_no_llegan_a_nada(cliente, ruta):
    metodo = cliente.post if ruta.startswith("/procesar") else cliente.get
    assert metodo(ruta, auth=AUTH).status_code in (404, 405)


@pytest.mark.integracion
@pytest.mark.skipif(not shutil.which("soffice"), reason="sin LibreOffice: correr en Docker")
def test_paquete_aprobado_desde_la_web(cliente, tmp_path):
    url = cliente.post("/procesar/C01", auth=AUTH, follow_redirects=False).headers["location"]
    pagina = cliente.get(url, auth=AUTH).text
    assert "Aprobar el envío a la supervisora" in pagina and "1_paquete_OSE23-2026_2026-03.pdf" in pagina
    sin_firma = cliente.post(f"{url}/decision", data={"accion": "aprobar"}, auth=AUTH)
    assert sin_firma.status_code == 400   # sin la firma del contratista no sale a la supervisora
    r = cliente.post(f"{url}/decision", data={"accion": "aprobar", "firma_contratista": "si"}, auth=AUTH)
    assert "enviar_supervisora" in r.text and "Resultado: paquete enviado a la supervisora" in r.text
    assert len(list((tmp_path / "datos" / "bandeja_salida").glob("*.json"))) == 1


# ─── Registro del contrato (una vez) y cobro del mes ───

def _registrar(cliente, caso):
    r = cliente.post("/contratos/leer", data={"caso": caso}, auth=AUTH)
    assert r.status_code == 200 and "Confirme lo que leyó el agente" in r.text
    token = re.search(r'name="token" value="([0-9a-f]{16})"', r.text).group(1)
    campos = dict(re.findall(r'name="(\w+)" type="(?:text|date)" value="([^"]*)"', r.text))
    campos |= dict(re.findall(r'type="hidden" name="(\w+)" value="([^"]*)"', r.text))
    campos |= {k: re.search(rf'<textarea id="{k}" name="{k}"[^>]*>(.*?)</textarea>', r.text, re.S).group(1)
               for k in ("objeto", "obligaciones")}
    campos |= {"token": token, "pensionado": "no"}
    r = cliente.post("/contratos/guardar", data=campos, auth=AUTH, follow_redirects=False)
    assert r.status_code == 303
    return r.headers["location"]


def test_registro_lee_la_orden_y_no_vuelve_a_pedirla(cliente):
    url = _registrar(cliente, "C04")
    pagina = cliente.get(url, auth=AUTH).text
    assert "OSE 27-2026" in pagina and "Lo que el agente recuerda" in pagina
    assert "pago final" in pagina and "Saldo" in pagina          # 4 pagos previos: el de junio es el final
    assert "K01" in cliente.get("/contratos", auth=AUTH).text


def test_cobro_con_error_se_ve_al_instante_sin_armar_nada(cliente, tmp_path):
    url = _registrar(cliente, "D01")                              # aportes por debajo de la base
    r = cliente.post(f"{url}/cobro", data={"formato": "A"}, auth=AUTH)
    assert "hay que corregir" in r.text and "V05" in r.text
    assert not (tmp_path / "datos" / "bandeja_salida").exists()    # ni correo de devolución ni paquete


def test_documento_real_se_rechaza(cliente):
    r = cliente.post("/contratos/leer", files={"orden": ("o.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF", "application/pdf")},
                     auth=AUTH)
    assert r.status_code == 400 and "No se pudo leer el PDF" in r.text


@pytest.mark.integracion
@pytest.mark.skipif(not shutil.which("soffice"), reason="sin LibreOffice: correr en Docker")
def test_cobro_del_mes_arma_el_paquete_y_el_saldo_baja(cliente):
    url = _registrar(cliente, "C01")                               # OSE de 4 meses, un pago previo
    r = cliente.post(f"{url}/cobro", data={"periodo": "03/2026", "valor": "3000000", "formato": "A"}, auth=AUTH,
                     follow_redirects=False)
    ejec = r.headers["location"]
    assert ejec.startswith("/ejecucion/K01-")
    pagina = cliente.get(ejec, auth=AUTH).text
    assert "Aprobar el envío a la supervisora" in pagina and "Volver al contrato K01" in pagina
    cliente.post(f"{ejec}/decision", data={"accion": "aprobar", "firma_contratista": "si"}, auth=AUTH)
    contrato = cliente.get(url, auth=AUTH).text
    assert "Enviado a la supervisora" in contrato and "2 pagos" in contrato
