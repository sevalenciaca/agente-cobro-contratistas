# Revisión previa del proyecto

Trabajo en grupos de la sesión 1, pasos 1 a 3 y 5. La guía completa está en el material del curso: `sesion-1/guia_proyecto_agentico.md`.

## Paso 1. Tres tareas candidatas

Buenas candidatas: se repiten, exigen decisiones y usan información no estructurada.

| # | Tarea | ¿Quién la hace hoy? | ¿Cada cuánto? | ¿Cuánto tarda? | ¿Qué errores aparecen? | ¿Qué datos usa? |
|---|---|---|---|---|---|---|
| A | | | | | | |
| B | | | | | | |
| C | | | | | | |

**Elegida:** _ · **Por qué:** _

## Paso 2. Lista de revisión antes de empezar

- [ ] Hay datos sin información personal, o podemos crear datos sintéticos.
- [ ] El éxito se comprueba con casos concretos.
- [ ] Las acciones irreversibles pasan por una persona.
- [ ] El costo por tarea y el tiempo de respuesta son aceptables.
- [ ] Cumple la Ley 1581 de 2012 de protección de datos personales.
- [ ] Cabe en seis capas, una por sesión del curso.

## Paso 3. Árbol de decisión

| Pregunta | Respuesta | Razón |
|---|---|---|
| 1. ¿Una sola llamada al modelo resuelve la tarea? (sí → LLM directo) | | |
| 2. ¿Los pasos son siempre los mismos? (sí → flujo) | | |
| 3. ¿El camino depende de lo que encuentra en cada paso? (sí → agente) | | |
| 4. ¿Hay subtareas de lectura que se pueden repartir? (sí → varios agentes, con cautela) | | |

Criterios para justificar un agente (basta uno): decisiones complejas, reglas difíciles de mantener, mucha información no estructurada.

**Decisión:** _

## Paso 4. Seis reglas de un buen requerimiento

- [ ] Una sola tarea central, en una o dos frases.
- [ ] Un criterio de éxito que se comprueba con casos.
- [ ] Cinco casos, cada uno con su entrada y su resultado esperado.
- [ ] Lo que el agente nunca debe hacer, escrito: _
- [ ] Los puntos en que decide una persona: _
- [ ] Costo máximo por tarea: _ · Tiempo de respuesta aceptable: _

## Paso 5. Nivel de la pila

**Nivel elegido:** _ (1 LLM directo · 2 flujo · 3 agente con herramientas · 4 conocimiento y memoria · 5 orquestación)

**Por qué no basta el nivel anterior:** _
