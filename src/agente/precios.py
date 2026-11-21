"""Precios por millón de tokens, en USD, en un solo lugar.

Consultados en la referencia de la API de Claude el 2026-11-21. Antes de citar
cifras en una entrega, confírmenlos en la página oficial de precios.
"""

CONSULTADO = "2026-11-21"

# Haiku 5.5: estas tarifas valen para prompts de hasta 100K tokens.
# Por encima de 100K suben a 0.50 / 2.50: mantengan los prompts por debajo.
PRECIOS = {
    "claude-haiku-5-5": {
        "entrada": 0.10,
        "salida": 0.50,
        "cache_lectura": 0.01,      # cerca de 0.1x la entrada
        "cache_escritura_5m": 0.125,  # 1.25x la entrada
    },
}

DESCUENTO_BATCH = 0.5  # la Batch API cobra la mitad de cada token, caché incluido


def costo_usd(modelo: str, uso: dict | None, batch: bool = False) -> float:
    """Costo de una llamada a partir del uso que reporta la respuesta.

    `uso` lleva las claves input_tokens, output_tokens, cache_read_input_tokens y
    cache_creation_input_tokens (las que falten cuentan como 0). Sin uso, el costo es 0:
    es el caso de las reglas deterministas del nivel 0.
    """
    if not uso:
        return 0.0
    p = PRECIOS[modelo]
    total = (
        uso.get("input_tokens", 0) * p["entrada"]
        + uso.get("output_tokens", 0) * p["salida"]
        + uso.get("cache_read_input_tokens", 0) * p["cache_lectura"]
        + uso.get("cache_creation_input_tokens", 0) * p["cache_escritura_5m"]
    ) / 1_000_000
    return total * DESCUENTO_BATCH if batch else total
