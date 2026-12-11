# Lectura de los PDF: campo por campo contra el YAML de cada caso

Generado el 2026-12-11 con `python -m cobro.evaluar_extraccion`. Formato A: el del generador sintético. Formato B: la misma planilla con el formato de otro operador.

| Variante | Documento | Formato | Documentos | Documentos perfectos | Campos acertados | Tokens entrada / salida por documento | Costo por documento (USD) |
|---|---|---|---|---|---|---|---|
| haiku-5-5 | arl | A | 15 | 15 | 60/60 (100 %) | 971 / 49 | 0.000122 |
| haiku-5-5 | orden | A | 17 | 17 | 187/187 (100 %) | 1883 / 243 | 0.000310 |
| haiku-5-5 | planilla | A | 17 | 17 | 153/153 (100 %) | 1598 / 122 | 0.000221 |
| haiku-5-5 | planilla | B | 17 | 16 | 152/153 (99 %) | 1551 / 110 | 0.000210 |
| reglas | arl | A | 15 | 15 | 60/60 (100 %) | 0 / 0 | 0.000000 |
| reglas | orden | A | 17 | 17 | 187/187 (100 %) | 0 / 0 | 0.000000 |
| reglas | planilla | A | 17 | 17 | 153/153 (100 %) | 0 / 0 | 0.000000 |
| reglas | planilla | B | 17 | 0 | 17/153 (11 %) | 0 / 0 | 0.000000 |

## Fallas

- reglas · C01 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · C02 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · C03 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · C04 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · C05 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · C06 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D01 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D02 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D03 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D04 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D05 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D06 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D07 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · D08 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- haiku-5-5 · D08 · planilla B: fecha_pago
- reglas · R01 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · R02 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
- reglas · R03 · planilla B: numero;fecha_pago;pagada;periodo;ibc;aporte_salud;aporte_pension;aporte_arl
