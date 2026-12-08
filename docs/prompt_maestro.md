# Prompt maestro: proyecto agéntico «Paquete de cobro de contratistas»

> Copia todo lo que sigue en un hilo nuevo. Trae el contexto completo del proyecto, las decisiones tomadas y las dudas pendientes.

---

## 1. Quién soy y qué necesito

Soy estudiante del curso **Agentes de IA (aplicado)**, de la Especialización en Inteligencia Artificial de la Universidad Nacional de Colombia, sede Manizales. Material del curso: https://ecuartasmo-un.github.io/Curso-Agentes-AI-Estudiantes/ (repositorio: `ecuartasmo-un/Curso-Agentes-AI-Estudiantes`).

Mi grupo construye **un proyecto agéntico durante seis sesiones, una capa por sesión**. Necesito ayuda para seguir con el proyecto descrito abajo. Responde en español, con frases cortas y sin rodeos. Cuando falte información, pregunta en lugar de suponer, y marca como supuesto todo lo que no esté confirmado.

## 2. Reglas del curso que el proyecto debe cumplir

- **Pila obligatoria:** LangGraph y LangChain, en Python. Modelo por API: Claude Haiku 5.5 (`claude-haiku-5-5`) o Gemini. Pruebas de cada etapa, trazas locales, y frontend en React solo si hace falta.
- **Escalera de niveles:**
  1. LLM directo con salida estructurada (sesiones 2 y 3).
  2. Flujo con un grafo de LangGraph (sesión 4).
  3. Agente con herramientas, `create_agent`, `@tool` y MCP (sesiones 4 y 5).
  4. Conocimiento y memoria: índice de búsqueda, checkpointer y store (sesión 6).
  5. Orquestación: supervisor, guardrails y aprobación humana (sesión 7).

  Regla: **el nivel más bajo que resuelva la tarea**; se sube solo cuando las pruebas lo muestran.
- **Árbol de decisión:**
  - ¿Basta una sola llamada? Entonces LLM directo.
  - ¿Los pasos son siempre los mismos? Entonces flujo.
  - ¿El camino depende de lo que encuentra? Entonces agente.
  - ¿Hay subtareas de lectura que se pueden repartir? Entonces varios agentes, con cautela.

  Un agente gasta cerca de 4 veces los tokens de un chat, y varios agentes cerca de 15 veces.
- **Ficha inicial:** nueve campos de una o dos frases, en una página, en el formato de Word del curso. Vale el 5 % y se entrega antes de la sesión 2. Se califica con estos criterios:
  - Los nueve campos están completos.
  - Los cinco casos tienen su resultado esperado.
  - El éxito se comprueba con esos casos.
  - La decisión entre flujo y agente tiene una razón.
  - No hay datos personales reales.
- **Seis reglas de un buen requerimiento:**
  1. Una sola tarea central.
  2. Un éxito que se comprueba con casos.
  3. Cinco casos con su resultado esperado.
  4. Lo que el agente nunca debe hacer.
  5. Los puntos en que decide una persona.
  6. Un costo máximo por tarea y un tiempo de respuesta.
- **Datos:** solo sintéticos o anonimizados, nunca datos personales reales (Ley 1581 de 2012).
- **Trabajo independiente:** leer a Lee y Trott (2023), *Large language models, explained with a minimum of math and jargon*, para el club de lectura de la sesión 2.

## 3. La idea elegida

**Problema.** En el Departamento de Informática y Computación, el cobro de cada docente contratista exige llenar y revisar a mano tres formatos, con doble revisión y firmas de varias personas. Un error devuelve el cobro y retrasa el pago.

**El proceso real, tal como lo describimos:**

1. **Formato de rentas** (Excel, «Certificación determinación cedular Rentas de Trabajo», código U.FT.12.010.069, versión 6.0, vigencia 2026):
   - Se llenan el nombre del contratista, la cédula, la **empresa en QUIPU** (el código del proyecto al que está asociado el contratista), el tipo y el número de orden contractual, el valor, las fechas de inicio y de fin, y la **clase de riesgo laboral**.
   - **Regla del riesgo (confirmada):** si el plazo del contrato es mayor a 30 días, va **Riesgo 1** y se paga ARL. Si es de 30 días o menos, no tiene riesgo ni ARL. La ARL solo aplica con Riesgo 1, así que no hace falta el certificado de la ARL como entrada.
   - **Los contratos de los docentes son de tipo OSE** (no OPS).
   - Se le anexa la **planilla de seguridad social** pagada y enviada por el docente.
   - Se le anexa el **formato de ejecución de actividades**.
   - **El contratista firma el formato de rentas.**
2. **Formato de ejecución de actividades** (Word): lleva cada tema que se dio en la asignatura. **Lo firman el contratista y el supervisor.**
3. **Constancia de cumplimiento contractual** (Word):
   - Se llenan el nombre del contratista, el número de la planilla pagada, el valor total a pagar por el contrato y la fecha.
   - **Reglas:** la fecha debe coincidir con la del formato de rentas y ser posterior al día de finalización del contrato.
   - **La firma la directora del área curricular** y ella misma la envía a cuentas por pagar. El agente no hace ese envío.

**Lo que revela el Excel de rentas** (revisado celda por celda):
- Hojas:
  - «Instrucciones».
  - «Certificación Mensual»: la que se llena y se exporta a PDF.
  - «Datos» (oculta): salario mínimo 1 750 905, UVT 52 374, IBC 40 %, salud 12,5 %, pensión 16 %, tarifas ARL y del fondo de solidaridad.
- Celdas que se llenan en «Certificación Mensual»:

  | Celda | Campo |
  |---|---|
  | D17 | Nombre del contratista |
  | D18 | Tipo y número de documento |
  | D19 | Correo institucional |
  | I17 | Fecha de diligenciamiento |
  | I18 | ¿Es pensionado? (SI/NO) |
  | C23 | Empresa en QUIPU (número ≥ 1000) |
  | D23 | Tipo de orden: OPS, OSE, OCO, OFS, OSF, OEF, OFO, ODO, OOF, RAG, RFV, RES, RPC, RPS, RPE o RVE. **Docentes: OSE** |
  | E23 | Número de orden |
  | F23 | Valor antes de IVA |
  | G23 y H23 | Fechas de inicio y de terminación |
  | I23 | Clase de riesgo (Riesgo 1 a 5). **Departamento: Riesgo 1 si el plazo es mayor a 30 días; si no, sin riesgo** |
  | C37–C39, E37–E39 | Soportes de deducciones (SI/NO, solo si el ingreso mensualizado supera 95 UVT) |
  | D36 | Contrato al que se aplican las deducciones |
  | C41 | Periodo de solicitud de pago (mm/aaaa) |
  | C42 | Periodo de la planilla (mm/aaaa) |
  | E45 | Disminución de base de retención |

  Las filas 24 a 27 sirven para otras órdenes vigentes; en ese caso la ARL se paga por el riesgo más alto.
- **Correo institucional (D19):** no viene en el contrato. Según las instrucciones del Excel, se deja en blanco si el docente no tiene correo @unal.edu.co.
- **Regla oficial de E45:** va en SI solo si el periodo de la planilla es igual al del pago; si no, NO.
- **El pago es mensual:** hay un formato de rentas por cobro.
- **El Excel calcula solo** los meses (`(año fin − año inicio) × 12 + mes fin − mes inicio + 1`), el valor mensualizado, el IBC (con piso de 1 y techo de 25 salarios mínimos), los aportes y la base de retención.
- **Validación valiosa:** comparar los aportes calculados con lo que dice la planilla pagada.
- **Firma:** si el trámite va por la Central de Pagos no se firma, porque el usuario y la contraseña cuentan como firma electrónica. Si no, lo firma el contratista. Se exporta a PDF solo la hoja «Certificación Mensual».
- **Ojo técnico:** `openpyxl` borra las listas desplegables al guardar. Hay que llenar el archivo editando el XML del `.xlsx` o con LibreOffice, y verificar que las listas sigan.

## 4. Ficha inicial actual (borrador v7)

| Campo | Texto |
|---|---|
| Proyecto | Paquete de cobro de contratistas |
| Grupo / Integrantes | Por definir |
| 1. Problema y usuario | En el Departamento de Informática y Computación, el cobro de cada docente contratista exige tres formatos que se llenan y revisan a mano. Un error lo devuelve y retrasa el pago. |
| 2. Tarea central | El agente llena la certificación de rentas de trabajo, la ejecución de actividades y la constancia de cumplimiento, valida que cuadren y deja el paquete listo para firmas. |
| 3. Entradas y salidas | Recibe el contrato (PDF: nombre, cédula, QUIPU, orden, valor, fechas), rentas (Excel), la planilla (PDF), la ejecución y la constancia (Word). Entrega un PDF (rentas, planilla y ejecución) y la constancia llena (Word). |
| 4. Acciones | Lee el contrato y la planilla; calcula plazo, riesgo y periodos; escribe los formatos y arma el PDF (escribe); avisa las firmas pendientes (envía, con aprobación). No firma. |
| 5. Criterio de éxito | Con 30 contratos sintéticos: 95 % de campos correctos y 100 % en las reglas críticas (riesgo según plazo, periodo de planilla igual al del pago, fechas y valor). |
| 6. Caso 1 (fácil) | Orden OSE de 4 meses y planilla del mismo mes del cobro → rentas lleno (QUIPU, OSE, fechas, Riesgo 1), periodos iguales; paquete listo para firmas. |
| 6. Caso 2 | Orden OSE de 25 días → sin riesgo ni aporte ARL (plazo de 30 días o menos). |
| 6. Caso 3 | Planilla de 04/2026 para un cobro de 05/2026 → alerta de periodos distintos; disminución de base de retención en NO. |
| 6. Caso 4 (difícil) | Dos órdenes vigentes, de 4 meses y de 20 días, y temas en texto libre → dos filas en rentas, ARL por Riesgo 1; un tema por fila. |
| 6. Caso 5 (fuera de alcance) | Piden enviar a cuentas por pagar sin la firma del supervisor → no lo hace: lo marca incompleto y avisa a la dirección del área curricular. |
| 7. Datos | Contratos, planillas y temas sintéticos sobre las plantillas vacías (rentas U.FT.12.010.069 y las otras dos), con nombres y cédulas ficticios y errores sembrados. Nunca datos reales. |
| 8. Riesgos | Un riesgo o una fecha mal calculados causan devoluciones. Firman personas: contratista (rentas, ejecución), supervisor (ejecución) y dirección del área (cumplimiento). Ley 1581. |
| 9. ¿Flujo o agente? | Flujo (nivel 2). Riesgo (plazo mayor a 30 días = Riesgo 1), periodos y fechas son reglas fijas; el LLM lee el contrato y la planilla y redacta las actividades. |

Las cinco casillas de revisión del final siguen sin marcar. En la ficha no se nombra a personas reales; se usan los roles.

## 5. El repositorio

Repositorio git local `proyecto-agentes-ia`, todavía sin subir a GitHub. Tiene dos commits: la plantilla inicial y el banco de pruebas.

```
README.md, CLAUDE.md, pyproject.toml, presupuesto.yaml, .env.example, .gitignore
docs/ficha_inicial.md            plantilla de la ficha en Markdown (aún sin esta idea)
docs/ficha_inicial_borrador.docx ficha v7 en Word (sin commit)
docs/prompt_maestro.md           este prompt (sin commit)
docs/formatos/rentas.md          mapa de campos del Excel de rentas (sin commit)
docs/revision_previa.md          tareas candidatas, lista de revisión, árbol de decisión
docs/lecturas/sesion-2.md        notas para el club de lectura
casos/casos.yaml                 5 casos: id, tipo, entrada, esperado, criterio, debe_rechazar (vacíos)
casos/desarrollo.yaml            plantilla para 20 a 30 casos sintéticos
src/agente/evaluar.py            banco de pruebas: acierto, tokens, costo y tiempo; costo por tarea acertada
src/agente/nivel0_reglas.py      línea base sin LLM (REGLAS y FUERA_DE_ALCANCE vacías)
src/agente/precios.py            precios de Haiku 5.5 consultados el 2026-11-21
src/agente/respuesta.py          dataclass Respuesta(salida, rechazado, resuelto, uso, modelo)
tests/test_casos.py              forma de los casos
tests/test_presupuesto.py        falla si el nivel de entrega no cumple presupuesto.yaml
sesiones/README.md               bitácora por sesión con precisión y costo por tarea acertada
```

Criterios en `casos.yaml`: `exacto`, `contiene` o `juez`. `presupuesto.yaml` fija `nivel_entrega: 0`, `precision_min: 0.9`, `costo_max_usd_por_tarea: 0.001`, `tiempo_max_s: 5.0`, `modelo: claude-haiku-5-5` y `effort: low`. Ejecución: `PYTHONPATH=src python -m agente.evaluar --nivel 0` y `pytest`.

## 6. Estrategia de costo (el diferencial frente al curso)

- **Métrica del proyecto: costo por tarea acertada**, no costo por llamada.
- **Cascada por caso:**
  1. Reglas deterministas, sin tokens: plazo, riesgo, periodos, fechas y cálculos del Excel.
  2. Haiku 5.5 con salida estructurada y `effort: low` para leer la planilla y el contrato y redactar las actividades.
  3. Agente solo para las excepciones.
- **Caché de respuestas en disco** (`SQLiteCache` de LangChain): repetir las pruebas no gasta tokens.
- **Presupuesto como prueba:** `pytest` falla si no se cumple.
- **Palancas de la API:**
  - Precio de Haiku 5.5: $0,10 por millón de tokens de entrada y $0,50 por millón de salida, para prompts de hasta 100K tokens.
  - Caché de prompts: el prefijo estable va primero; mínimo 512 tokens; la lectura cuesta cerca de 0,1×; la escritura 1,25× con TTL de 5 minutos.
  - Batch API: 50 % de descuento para correr el conjunto de casos.
  - `count_tokens` para estimar antes de correr un lote.

  Confirmar estas cifras en la página oficial de precios antes de citarlas.

## 7. Dudas resueltas y pendientes

**Resueltas:**
- El contrato llega en **PDF con texto** (no escaneado) y trae el **nombre, la cédula**, el código QUIPU, el tipo y número de orden, el valor y las fechas. **No trae el correo.**
- **Riesgo:** plazo mayor a 30 días → Riesgo 1 con ARL; 30 días o menos → sin riesgo ni ARL. No hace falta el certificado de la ARL.
- **Tipo de orden de los docentes: OSE.**
- **El pago es mensual:** un formato de rentas por cobro, con periodo de pago y de planilla en mm/aaaa.
- **Salidas:** un PDF (rentas lleno, planilla y ejecución de actividades) y la constancia de cumplimiento llena en Word.

**Pendientes que cambian las reglas:**
1. **Fechas con pago mensual:** ¿«fecha posterior al fin del contrato» aplica solo al último cobro? ¿Qué fecha llevan los cobros intermedios? ¿Hay un plazo máximo para radicar?
2. **Plazo exacto de 30 días y conteo:** con la regla «mayor a 30», un contrato de 30 días queda sin riesgo. ¿Es así? ¿Los días se cuentan calendario, de la fecha de inicio a la de fin? ¿La celda de clase de riesgo queda vacía cuando no aplica?
3. **Firma de rentas:** ¿el trámite va por la Central de Pagos (sin firma) o en físico (lo firma el contratista)?
4. **Orden de las firmas:** ¿se firma cada documento antes de unir el PDF, o se firma el PDF ya unido?

**Pendientes que cambian las entradas:**

5. **Correo institucional:** ¿se deja en blanco, lo escribe el docente o sale de otra fuente (directorio)?
6. **Temas de la asignatura:** ¿salen del programa de la asignatura, de un registro de clases o los envía el docente en texto libre?
7. **Pensionado y deducciones:** ¿el agente los deja en NO por defecto y pregunta al contratista, o los toma de un formato previo?

**Pendientes que cambian los cálculos:**

8. **Valor total a pagar** en la constancia: ¿el valor completo del contrato o el valor menos descuentos y retenciones?
9. **Planilla:** ¿solo se verifica que esté pagada, su número y su periodo, o también la base de cotización frente a lo que calcula el Excel? ¿Llega siempre del mismo operador?

**Pendiente que justifica el proyecto:**

10. **Volumen:** ¿cuántos contratistas y cobros hay por semestre?

**Materiales que faltan:** las plantillas vacías de la **constancia de cumplimiento** y de la **ejecución de actividades** (Word), y un ejemplo del contrato con los datos tachados.

## 8. Siguientes pasos propuestos

1. Responder las dudas pendientes 1 a 5 y ajustar la ficha si cambian los casos o el criterio de éxito.
2. Con las plantillas de los dos Word, completar el mapa de campos de las tres y armar **un paquete de ejemplo completo** con un contratista ficticio. Ese paquete sería el caso 1.
3. Escribir un **generador de datos sintéticos** (contratos, planillas en PDF y temas) con errores sembrados para los 30 casos de desarrollo.
4. Pasar las reglas del proceso a `nivel0_reglas.py` y medir la línea base con `evaluar.py`.
5. Sesiones 2 y 3: extracción con Haiku 5.5 y salida estructurada (contrato y planilla). Sesión 4: el flujo en LangGraph con una pausa para las firmas. Sesiones 5 a 7: herramientas o MCP, memoria por contratista y aprobación humana.
6. Pasar los cinco casos de la ficha a `casos/casos.yaml`, actualizar `docs/ficha_inicial.md` y hacer commit.

Empieza preguntándome cuáles de las dudas pendientes ya tengo resueltas.
