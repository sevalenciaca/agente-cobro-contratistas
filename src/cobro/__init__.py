"""Agente «Paquete de cobro de contratistas».

Arma, para el cobro mensual de un contratista (OSE u OPS), los dos PDF que se le envían a la
supervisora:
  1. el paquete: rentas + certificado ARL (si es Riesgo 1) + planilla + informe de ejecución (si aplica);
  2. la constancia de cumplimiento contractual.

Capas:
  reglas.py      nivel 0: reglas deterministas que replican el Excel oficial (costo cero)
  validar.py     validación cruzada entre la orden, la planilla y el certificado ARL
  formatos/      llenado de las plantillas oficiales (Excel por XML, Word con python-docx)
  pdf.py         conversión con LibreOffice y unión de PDFs
  paquete.py     el flujo completo de un expediente
"""
