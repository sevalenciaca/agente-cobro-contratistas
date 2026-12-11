# Paquete de cobro de contratistas

Proyecto del curso **Agentes de IA (aplicado)** · Especialización en Inteligencia Artificial · UNAL Manizales.

El contrato se registra **una vez** (el agente lee la orden y el certificado ARL, y una persona confirma). Cada mes solo entra **la planilla**: el agente la lee, la valida al instante y arma, para el cobro mensual del contratista (OSE u OPS), los **dos PDF que se le envían a la supervisora**:

1. **El paquete:** formato de rentas + certificado ARL (solo si es Riesgo 1) + planilla + informe de ejecución de actividades (si aplica).
2. **La constancia de cumplimiento contractual.**

Valida antes de armar: planilla pagada, documento, periodo, aportes frente a la base que calcula rentas, certificado ARL y fechas. Si algo no cuadra, no arma nada y deja un **borrador de devolución** para el contratista. Nunca firma ni envía a cuentas por pagar.

**Demo:** https://agentes-ai.sevalenciaca.site (con usuario y contraseña; solo expedientes sintéticos).

## Cómo funciona

```
validar ──┬─ rechazo  → responder_rechazo
          ├─ devolver → redactar_devolucion → ⏸ aprobación humana → enviar_devolucion | descartar
          └─ paquete  → redactar_actividades (Haiku 5.5 o reglas) → armar_documentos → ⏸ aprobación humana
                                                    ▲                                     │ aprobar → enviar_supervisora
                                                    └─────────────── editar ──────────────┤ rechazar → descartar
```

- **Reglas (nivel 0, costo cero):** riesgo según plazo, meses, aportes, E45, tipo de pago, fechas y anexos. Replican el Excel oficial y se verifican con un **doble cálculo** (LibreOffice recalcula rentas y se compara con Python).
- **LLM (Claude Haiku 5.5, `src/cobro/llm.py`):** reparte los temas del contratista entre las obligaciones y los redacta como actividades. Salida estructurada, `effort: low`, respuestas grabadas para no repetir gasto. Sin clave o si falla, sigue con las reglas.
- **Grafo (LangGraph, `src/cobro/grafo.py`):** pausa con `interrupt` antes de cualquier envío; estado en SQLite, así que la aprobación puede llegar después.
- **Seguridad:** la única acción hacia afuera es enviar, solo con aprobación, a la supervisora configurada en `config/dependencia.yaml` (nunca a una dirección del expediente ni del modelo). Los envíos son simulados (`datos/bandeja_salida/`). Datos sintéticos (Ley 1581).

## Cómo correrlo (solo hace falta Docker)

```bash
make build      # imagen con Python 3.13, LibreOffice y las versiones del curso
make test       # reglas, grafo, LLM (sin gastar tokens), web e integración con LibreOffice
make paquetes   # arma los 13 casos sintéticos en salida/<caso>/
make evaluar    # tabla de resultados J.7 de todas las capas (resultados/j7.md y j7.csv)
make web        # interfaz en http://127.0.0.1:8000 (APP_USER y APP_PASSWORD en .env)
```

Despliegue en el VPS: `despliegue/desplegar.sh` (ver `docs/despliegue.md`).

## Estado

| Pieza | Estado |
|---|---|
| Reglas nivel 0 (`reglas.py`) con las respuestas del doliente (`docs/proceso.md`) | ✅ |
| Validación cruzada (`validar.py`): V01–V19 y fuera de alcance | ✅ |
| Rentas por XML (conserva protección y listas) + doble cálculo con LibreOffice | ✅ |
| Constancia e informe (Word) + PDF + los dos PDF para la supervisora | ✅ |
| Grafo LangGraph con aprobación humana (aprobar, corregir actividades, rechazar) | ✅ |
| Interfaz web (FastAPI) y despliegue en VPS con HTTPS | ✅ |
| Redacción de actividades con Haiku 5.5 | ✅ en vivo: ~1.270 tokens de entrada, ~205 de salida, US$ 0,0002 y 1–3 s por paquete. Acierta 5/5 (reglas 3/5) y pass^3 = 5/5 |
| Guardrails: filtro de temas (entrada), obligación 0 del modelo, filtro de salida, destinatario fijo | ✅ 3 ataques (R01–R03) bloqueados |
| Banco de pruebas J.7 (`python -m cobro.evaluar`) | ✅ 152 pruebas, 17/17 de extremo a extremo: ver `resultados/j7.md` |
| Lectura de los PDF (`extraer.py`): reglas + Haiku 5.5, nombre y cédula tachados antes del modelo, solo PDF sintéticos | ✅ Haiku 100 % en el formato A y 99 % en el B (otro operador); reglas 11 % en el B. `make evaluar-lectura` → `resultados/extraccion.md` |
| Memoria por contrato (`registro.py`): el contrato se registra una vez; cada mes solo entra la planilla | ✅ saldo, pagos previos, número del pago parcial y próximo mes, calculados |
| Web: registrar contrato → confirmar lo leído → cobro del mes con validación al instante (sin correo de devolución) | ✅ `/contratos` |
| Firma del contratista confirmada antes de enviar a la supervisora | ✅ |
| 17 expedientes sintéticos: 6 de funcionamiento, 8 de desarrollo, 3 de robustez (ataques) | ✅ |

Documentación: `docs/proceso.md` (el proceso y las reglas confirmadas), `docs/plan_por_capas.md` (plan y pitch), `docs/prompt_maestro.md`, `docs/formatos/rentas.md`.

---

## Plantilla original del curso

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
