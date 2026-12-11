# Todo corre dentro de Docker: en el computador solo hace falta Docker.
DC = docker compose run --rm dev

.PHONY: build test reglas paquetes sinteticos shell web evaluar evaluar-lectura prod

build:          ## construye la imagen (Python 3.13 + LibreOffice + versiones del curso)
	docker compose build dev

test:           ## todas las pruebas (reglas + integración con LibreOffice)
	$(DC) pytest -q

reglas:         ## solo el nivel 0, sin LibreOffice (rápido)
	$(DC) pytest -q tests/test_reglas.py

paquetes:       ## arma los paquetes de todos los casos sintéticos en salida/
	$(DC) python -m cobro.paquete --todos

sinteticos:     ## genera los PDF de entrada sintéticos en datos/generados/
	$(DC) python -m cobro.sinteticos

shell:
	$(DC) bash

evaluar:        ## tabla J.7 de todas las capas en resultados/ (con respuestas grabadas, sin costo)
	$(DC) python -m cobro.evaluar

evaluar-lectura: ## lectura de los PDF campo por campo (reglas y Haiku grabado) en resultados/extraccion.md
	$(DC) python -m cobro.evaluar_extraccion

web:            ## interfaz web local en http://127.0.0.1:8000
	docker compose run --rm -p 127.0.0.1:8000:8000 dev uvicorn cobro.web:app --host 0.0.0.0 --port 8000 --reload

prod:           ## en el VPS: imagen de producción
	docker compose --profile prod up -d --build
