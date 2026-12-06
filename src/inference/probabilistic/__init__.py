"""Motores de inferência probabilística e o registro usado pela GUI."""

from src.inference.base import InferenceStats, ProbabilisticEngine
from src.inference.probabilistic.enumeration import EnumerationEngine
from src.inference.probabilistic.variable_elimination import VariableEliminationEngine

# Registro `id -> classe`. A GUI lista as chaves e usa `.name` como rótulo.
PROBABILISTIC_ENGINES: dict[str, type[ProbabilisticEngine]] = {
    "variable_elimination": VariableEliminationEngine,
    "enumeration": EnumerationEngine,
}

DEFAULT_PROBABILISTIC_ENGINE = "variable_elimination"


def create_probabilistic_engine(engine_id: str) -> ProbabilisticEngine:
    """Instancia o motor registrado em `engine_id`."""
    try:
        return PROBABILISTIC_ENGINES[engine_id]()
    except KeyError:
        known = ", ".join(PROBABILISTIC_ENGINES)
        raise ValueError(f"motor probabilístico desconhecido: {engine_id!r} (use: {known})") from None


__all__ = [
    "DEFAULT_PROBABILISTIC_ENGINE",
    "PROBABILISTIC_ENGINES",
    "EnumerationEngine",
    "InferenceStats",
    "VariableEliminationEngine",
    "create_probabilistic_engine",
]
