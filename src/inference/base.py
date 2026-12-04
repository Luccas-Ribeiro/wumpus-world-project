"""Contrato dos motores de inferência.

Cada família tem sua própria assinatura, porque as respostas são diferentes:
O lógico responde sim/não, o probabilístico responde uma probabilidade.
"""

from abc import ABC, abstractmethod
from typing import Any

from sympy.logic.boolalg import Boolean

from src.core.models import Position


class LogicalEngine(ABC):

    name: str

    @abstractmethod
    def entails(self, kb: Any, query: Boolean) -> bool:
        """True se a base implica logicamente a sentença `query`."""


class ProbabilisticEngine(ABC):

    name: str

    @abstractmethod
    def probability_of_pit(self, kb: Any, query: Position) -> float:
        """Probabilidade de a célula `query` conter poço, dada as evidências."""
