"""Contrato dos motores de inferência.

Cada família tem sua própria assinatura, porque as respostas são diferentes:
O lógico responde sim/não, o probabilístico responde uma probabilidade.
"""

import time
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from sympy.logic.boolalg import Boolean

from src.core.models import Position


class InferenceTimeoutError(Exception):
    """Lançada quando uma consulta ultrapassa o limite de tempo da decisão."""


@dataclass
class InferenceStats:
    """Números do motor pro benchmark. Os campos last_* são da última consulta."""

    queries: int = 0
    inferences: int = 0
    seconds: float = 0.0
    limit_hits: int = 0
    last_inferences: int = 0
    last_seconds: float = 0.0

    @property
    def mean_seconds(self) -> float:
        return self.seconds / self.queries if self.queries else 0.0


class LogicalEngine(ABC):

    name: str

    def __init__(self) -> None:
        self.stats = InferenceStats()
        self._counter = 0
        self._deadline: float | None = None

    def set_deadline(self, deadline: float | None) -> None:
        """Define um timestamp (perf_counter) limite para a decisão atual."""
        self._deadline = deadline

    def check_deadline(self) -> None:
        """Interrompe a inferência se o tempo limite da decisão já expirou."""
        if self._deadline is not None and time.perf_counter() > self._deadline:
            self.stats.limit_hits += 1
            raise InferenceTimeoutError("tempo limite da decisão excedido")

    def count(self, amount: int = 1) -> None:
        """Soma passos de inferência na consulta atual."""
        self._counter += amount

    def reset_stats(self) -> None:
        self.stats = InferenceStats()

    @abstractmethod
    def entails(self, kb: Any, query: Boolean) -> bool:
        """True se a base implica logicamente a sentença `query`."""


class ProbabilisticEngine(ABC):

    name: str

    def __init__(self) -> None:
        self.stats = InferenceStats()
        self._counter = 0
        self._tracking_depth = 0
        self._deadline: float | None = None

    def set_deadline(self, deadline: float | None) -> None:
        """Define um timestamp (perf_counter) limite para a decisão atual."""
        self._deadline = deadline

    def check_deadline(self) -> None:
        """Interrompe a inferência se o tempo limite da decisão já expirou."""
        if self._deadline is not None and time.perf_counter() > self._deadline:
            self.stats.limit_hits += 1
            raise InferenceTimeoutError("tempo limite da decisão excedido")

    def count(self, amount: int = 1) -> None:
        """Soma passos de inferência na consulta atual."""
        self._counter += amount

    def reset_stats(self) -> None:
        self.stats = InferenceStats()

    @contextmanager
    def _measure_query(self) -> Iterator[None]:
        """Mede tempo, consultas e passos de inferência sem dupla contagem."""
        self.check_deadline()
        if self._tracking_depth > 0:
            yield
            return
        self._tracking_depth += 1
        self._counter = 0
        start = time.perf_counter()
        try:
            yield
        finally:
            self._tracking_depth -= 1
            elapsed = time.perf_counter() - start
            self.stats.queries += 1
            self.stats.inferences += self._counter
            self.stats.seconds += elapsed
            self.stats.last_inferences = self._counter
            self.stats.last_seconds = elapsed

    @abstractmethod
    def probability_of_pit(self, kb: Any, query: Position) -> float:
        """Probabilidade de a célula `query` conter poço, dada as evidências."""

    def pit_probabilities(self, kb: Any) -> dict[Position, float]:
        """Probabilidade de poço em todas as células da grade (usada pelo heatmap).

        A implementação padrão consulta célula por célula. Um motor pode
        sobrescrever este método quando consegue responder tudo de uma vez.
        """
        with self._measure_query():
            return {
                Position(x, y): self.probability_of_pit(kb, Position(x, y))
                for y in range(kb.height)
                for x in range(kb.width)
            }
