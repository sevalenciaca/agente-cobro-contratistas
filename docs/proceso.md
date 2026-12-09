# El proceso de cobro, tal como lo hace hoy el área

Fuente: la descripción del doliente del proceso (integrante del grupo que hace estos cobros cada mes), sus respuestas a las preguntas del 9 de diciembre de 2026 y los documentos diligenciados que compartió como referencia. Esos documentos reales **no están en el repositorio** y no se usan como datos: solo sirvieron para ver el orden de los PDF y cómo se llena cada campo. Las personas se nombran por su rol.

## Qué entra

| Documento | De dónde sale | Qué se toma |
|---|---|---|
| Orden contractual (OSE u OPS) | El área, al contratar | Tipo y número de orden, año, empresa QUIPU, código SGF, nombre y documento del contratista, valor, fechas de inicio y fin, objeto, obligaciones específicas |
| Solicitud del CDP | El supervisor la envía al contratar | El correo institucional del contratista |
| Planilla PILA pagada | El contratista | Número, fecha de pago, periodo, IBC y aportes de salud, pensión y ARL |
| Certificado de afiliación ARL | El contratista | Solo si el contrato dura más de 30 días (Riesgo 1) |
| Temas o actividades del periodo | El contratista, en texto libre | Las actividades del informe de ejecución |

## Qué se le envía a la supervisora

Dos PDF, para que los revise, los firme y los envíe al área encargada:

1. **Un solo PDF, en este orden:** formato de rentas, certificado ARL (solo si es Riesgo 1; si no, no va), planilla y, al final, el informe de ejecución de actividades (si aplica).
2. **La constancia de cumplimiento contractual.**

Firman personas: el contratista firma rentas (no lo firma si el cobro va por la Central de Pagos) y el informe; la supervisora da el visto bueno del informe y firma la constancia. El agente no firma ni envía nada a cuentas por pagar.

## Los tres formatos

**Rentas (U.FT.12.010.069 v6, Excel protegido).** Datos del contratista y de las órdenes vigentes (todas las que no se han pagado completas), periodo, meses del contrato (meses calendario que toca), clase de riesgo y la pregunta E45 «¿la planilla es del periodo que se cobra?». La hoja calcula la base de cotización (40 % del valor mensualizado, con piso de un salario mínimo) y los aportes con redondeo a la centena.

**Informe de ejecución de actividades (U.FT.12.011.020, Word).** Número de la orden, contratista, periodo (todo el contrato), objeto, plazo y, por cada obligación específica, las actividades ejecutadas y el porcentaje de avance. Lo firman el contratista y la supervisora.

**Constancia de cumplimiento contractual (U.FT.12.010.053 v4, Word).** Modalidad (OSE, OPS…), número y año, «SGF - QUIPU», contratista y documento, número y fecha de pago de la planilla y el periodo, tipo de pago (parcial No. n, único o final, con su valor), satisfacción (Excelente), si se recibió informe final, la fecha y los datos de la supervisora.

## Reglas confirmadas por el doliente (9 de diciembre de 2026)

| | Pregunta | Respuesta | Cómo quedó en el agente |
|---|---|---|---|
| A | ¿Qué fecha llevan los documentos? | Lo importante es que la constancia sea posterior a la fecha de pago de la planilla, y ambas fechas posteriores a la terminación del contrato, no durante su curso | `reglas.fecha_documentos`: el día siguiente al mayor entre el pago de la planilla y el fin del periodo cobrado. En un pago parcial se interpreta «terminación» como el fin del periodo que se cobra (confirmado por el grupo el 9 de diciembre; el agente lo deja escrito en cada paquete). V13 y V16 lo validan |
| B | ¿El informe cubre el mes o todo el contrato? | Todo el contrato; en pagos parciales no se manda: solo va en el pago final | `reglas.lleva_informe`: solo en pago final o único. El periodo del informe es el contrato completo |
| C | ¿Qué porcentaje de avance se pone? | (No hubo una regla distinta) | 100 % de avance físico y financiero, como en los documentos de referencia (confirmado por el grupo el 9 de diciembre) |
| D | ¿Quién define el pago parcial? | El contratista: p. ej., contrato de $6.050.000 a dos meses, pide un parcial de $5.500.000 y el final por el resto | `Cobro.valor_solicitado` y `pagos_previos`. Parcial = lo que pide; final = el saldo. V17 a V19 validan |
| E | ¿Un contrato de exactamente 30 días paga ARL? | En teoría no, porque es un solo mes | Riesgo 1 solo si el plazo es **mayor** a 30 días, contando sin incluir el día final |
| F | ¿Qué periodo de la planilla se compara? | Se paga salud y pensión; solo se mira el periodo de pago de la planilla | E45 = SI cuando el periodo de la planilla es el del cobro y está pagada |
| G | ¿De dónde sale el correo del contratista? | De la solicitud del CDP, que el supervisor envía al contratar | El correo viene en el expediente; si no es @unal.edu.co, queda en blanco y alerta V15 |

Observación de los documentos reales: la planilla real redondea los aportes hacia arriba (p. ej. pensión 280.200 frente a 280.100 del Excel). Por eso la validación exige que la planilla sea **mayor o igual** a lo que calcula rentas, no igual.
