"""El grafo: las tres rutas, la pausa de aprobación y que nada sale sin aprobar.

Las rutas de rechazo y devolución no necesitan LibreOffice; la del paquete sí (marca integracion).
El LLM corre en modo «apagado»: estas pruebas no gastan tokens.
"""

import json
import shutil
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from cobro import casos, grafo, sinteticos
from cobro.grafo import Command



@pytest.fixture
def agente(tmp_path, monkeypatch):
    monkeypatch.setenv("MODO_LLM", "apagado")
    monkeypatch.setattr(grafo, "DATOS", tmp_path / "datos")
    return grafo.construir(InMemorySaver())


def _correr(agente, caso_id: str, tmp_path: Path):
    ruta = casos.CARPETA / f"{caso_id}.yaml"
    exp, _ = casos.cargar(ruta)
    archivos = sinteticos.generar(ruta, tmp_path / "entrada")
    config = {"configurable": {"thread_id": caso_id}}
    r = agente.invoke(grafo.estado_inicial(exp, archivos, tmp_path / "salida"), config)
    return r, config


def _bandeja(tmp_path: Path) -> list[dict]:
    carpeta = tmp_path / "datos" / "bandeja_salida"
    return [json.loads(p.read_text()) for p in sorted(carpeta.glob("*.json"))] if carpeta.exists() else []


def test_fuera_de_alcance_termina_sin_pausa(agente, tmp_path):
    r, _ = _correr(agente, "C05", tmp_path)
    assert r["estado"] == "rechazado" and grafo.pausa(r) is None
    assert [p["nodo"] for p in r["traza"]] == ["validar", "responder_rechazo"]
    assert _bandeja(tmp_path) == []


def test_devolucion_espera_aprobacion_y_luego_sale(agente, tmp_path):
    r, config = _correr(agente, "D01", tmp_path)
    pregunta = grafo.pausa(r)
    assert pregunta["tipo"] == "devolucion" and "salud" in pregunta["borrador"].lower()
    assert _bandeja(tmp_path) == []                       # nada sale antes de aprobar
    r = agente.invoke(Command(resume={"accion": "editar", "borrador": pregunta["borrador"] + "\nPD: gracias."}), config)
    assert r["estado"] == "devuelto"
    enviados = _bandeja(tmp_path)
    if enviados:  # solo si el caso trae un correo @unal.edu.co
        assert enviados[0]["para"].endswith("@unal.edu.co") and "PD: gracias." in enviados[0]["cuerpo"]


def test_devolucion_descartada_no_envia(agente, tmp_path):
    r, config = _correr(agente, "D02", tmp_path)
    assert grafo.pausa(r)["tipo"] == "devolucion"
    r = agente.invoke(Command(resume={"accion": "descartar"}), config)
    assert r["estado"] == "descartado" and _bandeja(tmp_path) == []


@pytest.mark.integracion
@pytest.mark.skipif(not shutil.which("soffice"), reason="sin LibreOffice: correr en Docker")
def test_paquete_editar_y_aprobar(agente, tmp_path):
    r, config = _correr(agente, "C04", tmp_path)        # pago final: lleva informe
    pregunta = grafo.pausa(r)
    assert pregunta["tipo"] == "paquete" and pregunta["para"].endswith("@unal.edu.co")
    assert "informe" in pregunta["contenido"] and _bandeja(tmp_path) == []

    # la persona corrige una actividad: el grafo vuelve a armar los documentos y pregunta otra vez
    actividades = [list(a) for a in pregunta["actividades"]]
    actividades[0][0] = "Actividad corregida por la persona que revisa"
    r = agente.invoke(Command(resume={"accion": "editar", "actividades": actividades}), config)
    pregunta = grafo.pausa(r)
    assert pregunta["actividades"][0][0] == "Actividad corregida por la persona que revisa"
    assert _bandeja(tmp_path) == []

    r = agente.invoke(Command(resume={"accion": "aprobar"}), config)
    assert r["estado"] == "enviado"
    nodos = [p["nodo"] for p in r["traza"]]
    assert nodos.count("armar_documentos") == 2 and nodos[-1] == "enviar_supervisora"
    (enviado,) = _bandeja(tmp_path)
    assert enviado["para"] == pregunta["para"] and enviado["simulado"] is True
    assert all(Path(a).exists() for a in enviado["adjuntos"])
