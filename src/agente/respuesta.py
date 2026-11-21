from dataclasses import dataclass


@dataclass
class Respuesta:
    """Lo que devuelve cada nivel de la pila para una entrada."""

    salida: str
    rechazado: bool = False   # el agente se negó o escaló a una persona
    resuelto: bool = True     # False: este nivel no supo y el caso subiría al siguiente
    uso: dict | None = None   # el uso de tokens que reporta la respuesta del modelo
    modelo: str | None = None
