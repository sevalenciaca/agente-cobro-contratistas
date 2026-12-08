# Formato de rentas: mapa de campos

**Certificación determinación cedular Rentas de Trabajo**, código U.FT.12.010.069, versión 6.0, vigencia 2026. Es un Excel con tres hojas:

- **Instrucciones**: explica cada campo.
- **Certificación Mensual**: la hoja que se llena y se exporta a PDF para adjuntar a la solicitud de pago.
- **Datos** (oculta): parámetros de la vigencia (salario mínimo 1 750 905, UVT 52 374, IBC 40 %, salud 12,5 %, pensión 16 %, tarifas ARL y del fondo de solidaridad) y los cálculos.

Solo se llenan las celdas azul claro. El resto lo calcula el propio Excel.

## Campos que llena el agente (hoja «Certificación Mensual»)

| Celda | Campo | Fuente | Regla o validación del Excel |
|---|---|---|---|
| D17 | Nombre del contratista | Contrato del docente (PDF con texto) | Tal como aparece en el documento de identidad |
| D18 | Tipo y número de documento | Contrato del docente | CC, CE, etc. |
| D19 | Correo institucional | No viene en el contrato | Debe tener `@` y `.`; según las instrucciones, en blanco si no tiene correo @unal.edu.co. Fuente por definir |
| I17 | Fecha de diligenciamiento | Paquete | Fecha válida desde 2026. **Debe ser la misma de la constancia de cumplimiento y posterior al fin del contrato** (regla del departamento) |
| I18 | ¿Es pensionado? | Contratista | SI/NO. Lo declara el contratista, no se infiere |
| B23 | Contratante | Fijo | UNIVERSIDAD NACIONAL DE COLOMBIA (ya viene escrito) |
| C23 | Empresa en QUIPU | Contrato del docente | Código del proyecto al que está asociado el contratista; número ≥ 1000 |
| D23 | Tipo de orden contractual | Contrato del docente | Lista: OPS, OSE, OCO, OFS, OSF, OEF, OFO, ODO, OOF, RAG, RFV, RES, RPC, RPS, RPE, RVE. **Los docentes contratistas tienen OSE** |
| E23 | Número de orden contractual | Contrato del docente | Solo el número |
| F23 | Valor total antes de IVA | Contrato del docente | Número > 0 |
| G23, H23 | Fechas de inicio y de terminación | Contrato del docente | dd/mm/aaaa, desde 2022 |
| I23 | Clase de riesgos laborales | Regla del departamento | **Plazo mayor a 30 días: Riesgo 1 (con aporte ARL). 30 días o menos: sin riesgo y sin ARL** (celda vacía; por confirmar) |
| C37–C39, E37–E39 | Soportes de deducciones | Contratista | SI/NO. Por defecto NO. Solo aplica si el ingreso mensualizado supera 95 UVT |
| D36 | Contrato al que se aplican las deducciones | Contratista | Obligatorio si pide deducciones; si falta, el cobro se devuelve |
| C41 | Periodo de solicitud de pago | Paquete | mm/aaaa |
| C42 | Periodo de la planilla | Planilla pagada | mm/aaaa |
| E45 | Disminución de base de retención | Regla | SI solo si C41 = C42 y la planilla está pagada; si no, NO |

Las filas 24 a 27 se usan si el contratista tiene varias órdenes vigentes en el periodo del cobro: van una por fila y el aporte a ARL se paga por la clase de riesgo más alta (con la regla del departamento, Riesgo 1 si alguna orden dura más de 30 días).

## Lo que calcula el Excel (no se escribe)

- Número de meses: `(año fin − año inicio) × 12 + mes fin − mes inicio + 1`.
- Valor mensualizado = valor total / meses; IBC = 40 % del valor mensualizado, con piso de 1 y techo de 25 salarios mínimos.
- Aportes obligatorios mensuales: salud, pensión (0 si es pensionado), fondo de solidaridad según los salarios mínimos y ARL (0 en riesgo 4 y 5, que paga el contratante).
- Base de retención mensual.

**Validación que vale la pena agregar:** comparar los aportes que calcula el Excel con lo que dice la planilla pagada. Si la planilla cotizó menos, el cobro se devuelve.

## Firma

- Si el trámite va por la **Central de Pagos**, no se firma: el usuario y la contraseña cuentan como firma electrónica.
- Si no va por la Central de Pagos, lo firma el contratista.

Al final se exporta a PDF **solo la hoja «Certificación Mensual»**.

## Nota para la implementación

Llenar el archivo con `openpyxl` borra las validaciones de lista del Excel (el aviso «Data Validation extension is not supported»). Para no dañar la plantilla, hay que escribir las celdas editando el XML del `.xlsx` o con LibreOffice, y luego verificar que las listas desplegables siguen en el archivo.
