# Imagen única para desarrollo y para el VPS.
# - base: Python 3.13 + LibreOffice sin interfaz (exporta rentas y los Word a PDF) + dependencias.
# - dev:  el código se monta desde el repo (docker compose run --rm dev ...).
# - prod: el código va dentro de la imagen; es la que corre en el VPS.
FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/src

# LibreOffice sin GUI y fuentes métricamente compatibles con Arial, Calibri y Cambria.
# DejaVu trae los glifos ☐ y ☒ de las casillas de la constancia.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libreoffice-calc-nogui libreoffice-writer-nogui \
      fonts-liberation2 fonts-crosextra-carlito fonts-crosextra-caladea fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 app \
 && mkdir -p /app/datos && chown app:app /app/datos
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

USER app

FROM base AS dev
CMD ["pytest", "-q"]

FROM base AS prod
COPY --chown=app:app src/ src/
COPY --chown=app:app plantillas/ plantillas/
COPY --chown=app:app casos/ casos/
COPY --chown=app:app config/ config/
ENV MODO_LLM=grabado
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=4)"
# Un solo proceso: el grafo y LibreOffice corren de a una ejecución (candado en cobro.web).
CMD ["uvicorn", "cobro.web:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
