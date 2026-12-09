"""Conversión a PDF con LibreOffice sin interfaz, y unión de PDFs.

Cada conversión usa un perfil de LibreOffice temporal y propio: así se pueden correr varias a la vez,
la configuración regional es es-CO (meses en español, punto de miles) y se decide si las fórmulas del
Excel se recalculan al abrir (OOXMLRecalcMode: 0 siempre, 1 nunca).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from pypdf import PdfWriter

LOCALE = "es-CO"


def _perfil(recalcular: bool) -> str:
    modo = 0 if recalcular else 1
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema">
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>{modo}</value></prop></item>
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="ODFRecalcMode" oor:op="fuse"><value>{modo}</value></prop></item>
<item oor:path="/org.openoffice.Setup/L10N"><prop oor:name="ooSetupSystemLocale" oor:op="fuse"><value>{LOCALE}</value></prop></item>
<item oor:path="/org.openoffice.Setup/L10N"><prop oor:name="ooLocale" oor:op="fuse"><value>es</value></prop></item>
</oor:items>
"""


def _soffice(origen: Path, carpeta: Path, formato: str, recalcular: bool = True, timeout: int = 180) -> Path:
    binario = shutil.which("soffice") or shutil.which("libreoffice")
    if not binario:
        raise RuntimeError("LibreOffice no está instalado: corre esto dentro del contenedor (docker compose run --rm dev ...)")
    carpeta.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lo-perfil-") as perfil:
        user = Path(perfil) / "user"
        user.mkdir()
        (user / "registrymodifications.xcu").write_text(_perfil(recalcular), encoding="utf-8")
        r = subprocess.run(
            [binario, "--headless", "--norestore", "--nologo", f"-env:UserInstallation=file://{perfil}",
             "--convert-to", formato, "--outdir", str(carpeta), str(origen)],
            capture_output=True, text=True, timeout=timeout)
    extension = formato.split(":")[0]
    salida = carpeta / f"{origen.stem}.{extension}"
    if r.returncode != 0 or not salida.exists():
        raise RuntimeError(f"LibreOffice no pudo convertir {origen.name}: {r.stdout} {r.stderr}")
    return salida


def a_pdf(origen: Path, carpeta: Path, recalcular: bool = True) -> Path:
    return _soffice(origen, carpeta, "pdf", recalcular)


def recalcular_xlsx(origen: Path, carpeta: Path) -> Path:
    """Abre el .xlsx en LibreOffice, recalcula y lo guarda en otra carpeta (para leer los resultados)."""
    return _soffice(origen, carpeta, "xlsx:Calc MS Excel 2007 XML", recalcular=True)


def unir(pdfs: list[Path], destino: Path) -> Path:
    escritor = PdfWriter()
    for p in pdfs:
        escritor.append(str(p))
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "wb") as f:
        escritor.write(f)
    return destino


def paginas(pdf: Path) -> int:
    from pypdf import PdfReader
    return len(PdfReader(str(pdf)).pages)
