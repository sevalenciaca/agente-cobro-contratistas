# Bitácora por sesión

Una entrada por sesión: qué capa se agregó, cómo le fue en el banco de pruebas y qué falta. Las cifras salen de `resultados/nivel<N>.json`.

| Sesión | Capa | Qué se agregó | Precisión | Costo por tarea acertada | Pendiente |
|---|---|---|---|---|---|
| 1 | Idea | Ficha, cinco casos, presupuesto y banco de pruebas | — | — | Completar la ficha con los ajustes del docente |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |
| 6 | | | | | |
| 7 | | | | | |
| 9-dic | Flujo + agente | Reglas confirmadas con el doliente, formatos oficiales llenos, grafo LangGraph con aprobación humana, nodo Haiku 5.5 (grabado), web y VPS | 13/13 casos sintéticos en las pruebas (nivel 0) | Haiku 5.5 redactando actividades: US$ 0,0002 por paquete (5 llamadas en vivo, US$ 0,0010 en total) | Extracción desde PDF, J.7, un caso donde las reglas fallen al asignar |
| 9-dic (2) | Guardrails + evaluación | Filtros de entrada y salida, obligación 0, casos C06 y R01–R03, banco J.7 de todas las capas | 17/17 extremo a extremo; modelo 5/5 frente a reglas 3/5; pass^3 5/5 | US$ 0,00009 por tarea acertada (US$ 0,0002 por paquete con informe) | Ficha secciones 1–8, pitch, extracción desde PDF |
| 11-dic | Lectura de PDF + memoria por contrato | `extraer.py` (reglas y Haiku 5.5 leen orden, planilla y ARL; nombre y cédula se tachan antes del modelo; solo PDF sintéticos), `registro.py` (el contrato se registra una vez; saldo, pagos y próximo mes), web de registro y cobro mensual con validación al instante, confirmación de la firma del contratista antes de enviar | Lectura: Haiku 100 % en el formato A y 99 % (152/153 campos) en el formato B de otro operador; reglas 100 % en A y 11 % en B | US$ 0,0002 por planilla leída; registro del contrato US$ 0,0004 (orden + ARL), una vez | Lenguaje natural para las excepciones del mes; desplegar; medir con el área |
