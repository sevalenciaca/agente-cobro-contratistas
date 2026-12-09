"""Ayudas para llenar las plantillas Word oficiales sin romper su formato ni sus controles."""

from __future__ import annotations

import copy
import re
from datetime import date
from pathlib import Path

import yaml
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
AUTOR = "Agente de cobro de contratistas"
CONFIG = Path(__file__).resolve().parents[3] / "config" / "dependencia.yaml"


def dependencia() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def fecha_larga(d: date) -> str:
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def periodo_largo(periodo: str) -> str:
    mes, anio = periodo.split("/")
    return f"{MESES[int(mes) - 1]} de {anio}"


def pesos(v: int) -> str:
    return f"{v:,.0f}".replace(",", ".")


def texto(el) -> str:
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def runs_libres(p) -> list:
    """Los w:r del párrafo que no están dentro de un control de contenido."""
    return [r for r in p.findall(qn("w:r"))]


def sin_resaltado(el) -> None:
    """Quita el resaltado, el sombreado y el color con que la plantilla marca los campos por llenar."""
    for rpr in el.iter(qn("w:rPr")):
        for etiqueta in ("w:highlight", "w:shd", "w:color"):
            for x in rpr.findall(qn(etiqueta)):
                rpr.remove(x)


def alinear_izquierda(tc) -> None:
    for p in tc.findall(qn("w:p")):
        ppr = p.find(qn("w:pPr"))
        if ppr is None:
            ppr = p.makeelement(qn("w:pPr"), {})
            p.insert(0, ppr)
        jc = ppr.find(qn("w:jc"))
        if jc is None:
            jc = ppr.makeelement(qn("w:jc"), {})
            ppr.append(jc)
        jc.set(qn("w:val"), "left")


def poner_texto_run(r, valor: str) -> None:
    sin_resaltado(r)
    ts = r.findall(qn("w:t"))
    if not ts:
        t = r.makeelement(qn("w:t"), {})
        r.append(t)
        ts = [t]
    ts[0].text = valor
    ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    for t in ts[1:]:
        r.remove(t)


def reemplazar_en_parrafo(p, buscar: str, poner: str) -> bool:
    """Reemplaza un texto que cabe en un solo run (los marcadores tipo «[SEDE]»)."""
    for r in p.iter(qn("w:r")):
        for t in r.findall(qn("w:t")):
            if t.text and buscar in t.text:
                t.text = t.text.replace(buscar, poner)
                sin_resaltado(p)
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                return True
    return False


def llenar_guiones(p, valores: list[str]) -> None:
    """Cambia cada línea de guiones bajos (que puede estar partida en varios runs) por el siguiente valor.

    Se trabaja sobre los runs del párrafo que están fuera de los controles de contenido: se une su texto,
    se reemplazan las líneas y el resultado queda en el primer run; los demás quedan vacíos.
    """
    runs = [r for r in runs_libres(p) if r.findall(qn("w:t"))]
    unido = "".join(texto(r) for r in runs)
    pendientes = list(valores)
    nuevo = re.sub(r"_{2,}", lambda m: pendientes.pop(0) if pendientes else m.group(0), unido)
    if nuevo == unido:
        return
    # Conserva los runs que no tienen guiones antes del primero que sí.
    primero = next(i for i, r in enumerate(runs) if "_" in texto(r))
    prefijo = "".join(texto(r) for r in runs[:primero])
    poner_texto_run(runs[primero], nuevo[len(prefijo):])
    for r in runs[primero + 1:]:
        poner_texto_run(r, "")


def marcar_casilla(sdt) -> None:
    """Marca una casilla de verificación (w14:checkbox) y cambia su glifo a ☒."""
    pr = sdt.find(qn("w:sdtPr"))
    caja = pr.find(f"{{{W14}}}checkbox")
    caja.find(f"{{{W14}}}checked").set(f"{{{W14}}}val", "1")
    marcado = chr(int(caja.find(f"{{{W14}}}checkedState").get(f"{{{W14}}}val"), 16))
    for t in sdt.find(qn("w:sdtContent")).iter(qn("w:t")):
        t.text = marcado


def quitar_marcador(sdt) -> None:
    """Quita el estado «texto de ejemplo» de un control (y de los controles que lo contienen)."""
    actual = sdt
    while actual is not None:
        if actual.tag == qn("w:sdt"):
            pr = actual.find(qn("w:sdtPr"))
            for ph in pr.findall(qn("w:showingPlcHdr")):
                pr.remove(ph)
        actual = actual.getparent()
    for rs in sdt.iter(qn("w:rStyle")):
        if "marcador" in (rs.get(qn("w:val")) or "").lower() or "placeholder" in (rs.get(qn("w:val")) or "").lower():
            rs.getparent().remove(rs)


def poner_texto_control(sdt, valor: str) -> None:
    contenido = sdt.find(qn("w:sdtContent"))
    ts = list(contenido.iter(qn("w:t")))
    ts[0].text = valor
    for t in ts[1:]:
        t.text = ""
    quitar_marcador(sdt)


def celdas(fila) -> list:
    """Las w:tc reales de una fila (una por celda, aunque abarque varias columnas)."""
    return fila._tr.findall(qn("w:tc"))


def poner_en_celda(tc, valor: str, agregar: bool = False) -> None:
    """Escribe en el primer párrafo de una celda; con agregar, a continuación del texto que tenga."""
    p = tc.find(qn("w:p"))
    runs = p.findall(qn("w:r"))
    if agregar or not runs:
        nuevo = p.makeelement(qn("w:r"), {})
        if runs and runs[-1].find(qn("w:rPr")) is not None:
            rpr = copy.deepcopy(runs[-1].find(qn("w:rPr")))
            for b in rpr.findall(qn("w:b")) + rpr.findall(qn("w:bCs")):
                rpr.remove(b)
            nuevo.append(rpr)
        p.append(nuevo)
        poner_texto_run(nuevo, (" " if agregar and runs else "") + valor)
        return
    poner_texto_run(runs[0], valor)
    for r in runs[1:]:
        poner_texto_run(r, "")


def varios_parrafos(tc, lineas: list[str]) -> None:
    """Una línea por párrafo dentro de la celda (clona el formato del primer párrafo)."""
    p0 = tc.find(qn("w:p"))
    for extra in tc.findall(qn("w:p"))[1:]:
        tc.remove(extra)
    poner_en_celda(tc, lineas[0] if lineas else "")
    anterior = p0
    for linea in lineas[1:]:
        p = copy.deepcopy(p0)
        anterior.addnext(p)
        r = p.findall(qn("w:r"))
        poner_texto_run(r[0], linea)
        for x in r[1:]:
            p.remove(x)
        anterior = p


def metadatos(doc) -> None:
    doc.core_properties.author = AUTOR
    doc.core_properties.last_modified_by = AUTOR


__all__ = ["Paragraph"]
