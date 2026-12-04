"""Base probabilística com a rede de poços e brisas."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from src.core.config import DEFAULT_PIT_RATIO
from src.core.generator import START
from src.core.models import Position, neighbors
from src.inference.base import ProbabilisticEngine
from src.inference.probabilistic.wumpus import wumpus_distribution
from src.kb.kb_base import KnowledgeBase


@dataclass(frozen=True, slots=True)
class PitBreezeNetwork:
    """Rede com priors independentes de poço e brisas determinadas pelos vizinhos."""

    pit_priors: Mapping[Position, float]
    breeze_parents: Mapping[Position, tuple[Position, ...]]

    def breeze_probability(self, position: Position, pits: Mapping[Position, bool]) -> float:
        """P(brisa | presença ou ausência de poço em cada célula vizinha)."""
        return float(any(pits[parent] for parent in self.breeze_parents[position]))


class ProbabilisticKB(KnowledgeBase[float, ProbabilisticEngine]):
    """Fornece a rede e as evidências de cada episódio ao motor probabilístico."""

    def __init__(
        self,
        engine: ProbabilisticEngine,
        width: int,
        height: int | None = None,
        *,
        pit_prior: float = DEFAULT_PIT_RATIO,
    ) -> None:
        super().__init__(engine, width, height)
        if not 0.0 <= pit_prior <= 1.0:
            raise ValueError("a probabilidade a priori de poço deve estar entre 0 e 1")

        priors = {
            position: 0.0 if position == START else pit_prior for position in self._positions
        }
        parents = {
            position: tuple(neighbors(position, self.width, self.height))
            for position in self._positions
        }
        self.network = PitBreezeNetwork(MappingProxyType(priors), MappingProxyType(parents))

    @property
    def pit_evidence(self) -> dict[Position, bool]:
        """Células cuja ausência de poço já é conhecida."""
        return dict.fromkeys(self._visited, False)

    @property
    def breezes(self) -> dict[Position, bool]:
        """Presença ou ausência de brisa nas células observadas."""
        return self._breezes.copy()

    @property
    def stenches(self) -> dict[Position, bool]:
        """Presença ou ausência de fedor desde o último movimento do Wumpus."""
        return self._stenches.copy()

    @property
    def wumpus_alive(self) -> bool:
        """False depois que o grito confirma a morte do Wumpus."""
        return self._wumpus_alive

    @property
    def wumpus_safe_cells(self) -> frozenset[Position]:
        """Células sabidamente sem Wumpus desde o último movimento dele."""
        return frozenset(self._wumpus_safe)

    def ask(self, position: Position) -> float:
        """Consulta a probabilidade de um poço na posição."""
        self._validate_position(position)
        return self._engine.probability_of_pit(self, position)

    def pit_probabilities(self) -> dict[Position, float]:
        """Probabilidade de poço em todas as células (base do heatmap)."""
        return self._engine.pit_probabilities(self)

    def wumpus_probabilities(self) -> dict[Position, float]:
        """Probabilidade de Wumpus em todas as células, só com a evidência recente."""
        return wumpus_distribution(self)

    def ask_wumpus(self, position: Position) -> float:
        """Consulta a probabilidade de o Wumpus estar na posição."""
        self._validate_position(position)
        return self.wumpus_probabilities()[position]
