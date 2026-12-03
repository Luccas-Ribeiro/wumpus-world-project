"""Motores lógicos. A GUI usa LOGICAL_ENGINES pra listar as opções."""

from src.inference.logical.common import CNFEngine, InferenceStats
from src.inference.logical.dpll import DPLLEngine
from src.inference.logical.forward_chaining import ForwardChainingEngine
from src.inference.logical.resolution import ResolutionEngine

LOGICAL_ENGINES: dict[str, type[CNFEngine]] = {
    engine.name: engine for engine in (DPLLEngine, ResolutionEngine, ForwardChainingEngine)
}


def create_logical_engine(name: str) -> CNFEngine:
    """Cria o motor pelo nome que aparece na interface."""
    try:
        return LOGICAL_ENGINES[name]()
    except KeyError:
        options = ", ".join(LOGICAL_ENGINES)
        raise ValueError(f"motor lógico desconhecido: {name!r} (opções: {options})") from None


__all__ = [
    "LOGICAL_ENGINES",
    "CNFEngine",
    "DPLLEngine",
    "ForwardChainingEngine",
    "InferenceStats",
    "ResolutionEngine",
    "create_logical_engine",
]
