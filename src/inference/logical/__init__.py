"""Motores lógicos. A GUI usa LOGICAL_ENGINES pra listar as opções."""

from src.inference.logical.common import CNFEngine, InferenceStats
from src.inference.logical.dpll import DPLLEngine
from src.inference.logical.forward_chaining import ForwardChainingEngine
from src.inference.logical.resolution import ResolutionEngine

# Registro `id -> classe`. A GUI lista as chaves e usa `.name` como rótulo.
LOGICAL_ENGINES: dict[str, type[CNFEngine]] = {
    "dpll": DPLLEngine,
    "resolution": ResolutionEngine,
    "forward_chaining": ForwardChainingEngine,
}

DEFAULT_LOGICAL_ENGINE = "dpll"


def create_logical_engine(engine_id: str) -> CNFEngine:
    """Instancia o motor lógico registrado em `engine_id`."""
    try:
        return LOGICAL_ENGINES[engine_id]()
    except KeyError:
        options = ", ".join(LOGICAL_ENGINES)
        raise ValueError(f"motor lógico desconhecido: {engine_id!r} (opções: {options})") from None


__all__ = [
    "DEFAULT_LOGICAL_ENGINE",
    "LOGICAL_ENGINES",
    "CNFEngine",
    "DPLLEngine",
    "ForwardChainingEngine",
    "InferenceStats",
    "ResolutionEngine",
    "create_logical_engine",
]
