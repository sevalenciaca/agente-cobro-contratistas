# Reglas del proyecto

Proyecto del curso Agentes de IA (aplicado), UNAL Manizales. Pila: LangChain y LangGraph, modelo Claude Haiku 5.5.

- Nunca datos personales reales: solo datos sintéticos o anonimizados (Ley 1581 de 2012). Las claves van en `.env`, que no se sube.
- El nivel más bajo primero: reglas (nivel 0), luego LLM directo, flujo, agente. Se sube de nivel solo cuando `python -m agente.evaluar` muestra casos que el nivel actual no resuelve.
- Toda capa nueva entra con su prueba y su costo medido, y deja una fila en `sesiones/README.md`.
- La métrica del proyecto es el costo por tarea acertada, no el costo por llamada. Los límites están en `presupuesto.yaml`, y `pytest` falla si no se cumplen.
- Ahorro de tokens: el prefijo estable (instrucciones, ejemplos, herramientas) va primero para que se cachee; salida estructurada; `effort: low` explícito; la Batch API para correr el conjunto completo de casos. Los precios se cambian solo en `src/agente/precios.py`.
- No se hacen llamadas pagadas a la API sin que el grupo lo apruebe.

## El agente de cobro (`src/cobro/`)

- Todo corre en Docker (`make test`, `make paquetes`, `make web`): no se instala nada en el computador.
- Evaluación: `make evaluar` (o `python -m cobro.evaluar --pass-k 3` en vivo) escribe `resultados/j7.md` y `j7.csv`; los casos están en `casos/expedientes/` (C = funcionamiento, D = desarrollo, R = robustez/ataques).
- Mapa: `extraer.py` (lee orden, planilla y ARL en PDF: reglas + Haiku; tacha nombre y cédula; solo PDF sintéticos) · `registro.py` (memoria por contrato en SQLite) · `seguridad.py` (filtros de entrada y salida) · `reglas.py` (nivel 0) · `validar.py` (V01–V19) · `formatos/` (rentas por XML, constancia e informe con python-docx) · `paquete.py` (los dos PDF) · `llm.py` (Haiku 5.5) · `grafo.py` (LangGraph con `interrupt`) · `web.py` (FastAPI).
- El proceso y las reglas confirmadas por el doliente están en `docs/proceso.md`. Una regla nueva entra con su prueba en `tests/test_reglas.py` y, si cambia un documento, en `tests/test_paquete.py`.
- Rentas se llena editando el XML de las celdas desbloqueadas: openpyxl borra la protección y las listas. E45 lleva espacios (`"  SI  "`).
- La única acción hacia afuera es enviar, y solo después de la aprobación humana del grafo. El destinatario sale de `config/dependencia.yaml`, nunca del expediente ni del modelo.
- Los documentos reales que compartió el doliente quedan fuera del repositorio y del servidor. Las personas se nombran por su rol (la supervisora, el contratista).
- VPS: `despliegue/desplegar.sh` instala el sitio en el nginx compartido como archivo de `conf.d` y valida con `nginx -t` antes de recargar. No se edita el `nginx.conf` de los otros proyectos del servidor.
