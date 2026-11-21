# Proyecto agéntico

Plantilla del proyecto del curso **Agentes de IA (aplicado)** · Especialización en Inteligencia Artificial · UNAL Manizales.

Material del curso: https://ecuartasmo-un.github.io/Curso-Agentes-AI-Estudiantes/

| Proyecto | _(por definir)_ |
|---|---|
| Grupo | _(por definir)_ |
| Integrantes | _(por definir)_ |
| Nivel de la pila (hipótesis) | _(por definir: ver [la ficha](docs/ficha_inicial.md#9-flujo-o-agente))_ |

## Estructura

```
docs/
  ficha_inicial.md        Los requerimientos iniciales: 9 campos y 5 casos (sesión 1)
  revision_previa.md      La lista de revisión antes de empezar y el árbol de decisión
  lecturas/               Notas para el club de lectura de cada sesión
casos/
  casos.yaml              Los cinco casos de la ficha, como datos de prueba
  desarrollo.yaml         20 a 30 casos sintéticos para medir cada nivel
presupuesto.yaml          Precisión mínima, costo máximo por tarea y tiempo máximo (regla 6)
datos/sinteticos/         Datos sintéticos o anonimizados. Nunca datos personales reales
src/agente/
  evaluar.py              Banco de pruebas: acierto, tokens, costo y tiempo por caso
  nivel0_reglas.py        Línea base sin LLM, con costo cero
  precios.py              Precios por millón de tokens, en un solo lugar
tests/                    Forma de los casos y cumplimiento del presupuesto
sesiones/                 Bitácora: qué capa se agregó en cada sesión
CLAUDE.md                 Reglas del proyecto para trabajar con Claude Code
```

## Cómo se decide cada nivel

Primero las pruebas y después el agente. Cada nivel se mide con los mismos casos y se compara por **costo por tarea acertada**: el costo total dividido entre los casos que acertó. Una llamada barata que se equivoca no es barata.

```bash
python -m agente.evaluar --nivel 0                            # los cinco casos de la ficha
python -m agente.evaluar --nivel 0 --casos casos/desarrollo.yaml
pytest                                                        # falla si no se cumple presupuesto.yaml
```

La idea es una cascada: lo que resuelven las reglas no paga tokens, lo que queda va a Haiku 5.5 con salida estructurada, y solo los casos difíciles llegan al agente. El evaluador guarda las respuestas del modelo en `.cache/`, así que repetir las pruebas sin cambiar el prompt no gasta tokens.

## Ruta del curso

Se elige el nivel más bajo que resuelva la tarea y se sube solo cuando las pruebas muestren que hace falta.

| Nivel | Cuándo usarlo | Piezas | Sesión |
|---|---|---|---|
| 1. LLM directo | Una sola llamada resuelve la tarea | Modelo de chat de LangChain con salida estructurada | 2 y 3 |
| 2. Flujo | Los pasos son siempre los mismos | Grafo de LangGraph con nodos y aristas condicionales | 4 |
| 3. Agente con herramientas | El camino depende de lo que encuentra | `create_agent`, herramientas con `@tool`, MCP | 4 y 5 |
| 4. Conocimiento y memoria | Documentos propios o memoria entre conversaciones | Búsqueda sobre un índice, checkpointer y store | 6 |
| 5. Orquestación | Subtareas separables o acciones de riesgo | Supervisor y subagentes, guardrails, aprobación humana | 7 |

## Primeros pasos

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # y pon tu clave de API en .env (no se sube al repositorio)
pytest
```

Mientras `casos/casos.yaml` no tenga los cinco casos completos, la prueba de los casos queda marcada como omitida.

## Entregas de la sesión 1

- [ ] Ficha inicial completa ([docs/ficha_inicial.md](docs/ficha_inicial.md)), entregada en el formato de Word del curso, de una página, con el nombre del grupo. Vale el 5 %.
- [ ] Los cinco casos copiados a [casos/casos.yaml](casos/casos.yaml), con su criterio de calificación.
- [ ] Los límites de [presupuesto.yaml](presupuesto.yaml) ajustados a la idea (son la regla 6 de la guía).
- [ ] Opcional, para llegar adelantados a la sesión 2: los casos de desarrollo y la medición del nivel 0.
- [ ] Notas de la lectura de Lee y Trott (2023) en [docs/lecturas/sesion-2.md](docs/lecturas/sesion-2.md).
