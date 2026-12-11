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
    r = cliente.post(f"{url}/decision", data={"accion": "aprobar"}, auth=AUTH)
    assert "enviar_supervisora" in r.text and "Resultado: paquete enviado a la supervisora" in r.text
    assert len(list((tmp_path / "datos" / "bandeja_salida").glob("*.json"))) == 1
