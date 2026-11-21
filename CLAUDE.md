# Reglas del proyecto

Proyecto del curso Agentes de IA (aplicado), UNAL Manizales. Pila: LangChain y LangGraph, modelo Claude Haiku 5.5.

- Nunca datos personales reales: solo datos sintéticos o anonimizados (Ley 1581 de 2012). Las claves van en `.env`, que no se sube.
- El nivel más bajo primero: reglas (nivel 0), luego LLM directo, flujo, agente. Se sube de nivel solo cuando `python -m agente.evaluar` muestra casos que el nivel actual no resuelve.
- Toda capa nueva entra con su prueba y su costo medido, y deja una fila en `sesiones/README.md`.
- La métrica del proyecto es el costo por tarea acertada, no el costo por llamada. Los límites están en `presupuesto.yaml`, y `pytest` falla si no se cumplen.
- Ahorro de tokens: el prefijo estable (instrucciones, ejemplos, herramientas) va primero para que se cachee; salida estructurada; `effort: low` explícito; la Batch API para correr el conjunto completo de casos. Los precios se cambian solo en `src/agente/precios.py`.
- No se hacen llamadas pagadas a la API sin que el grupo lo apruebe.
