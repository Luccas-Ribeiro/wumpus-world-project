"""Extrai da base probabilística o problema de inferência sobre poços.

Modelo (6.1): cada célula, exceto o início, tem um poço independente com
probabilidade `p`, e a brisa de uma célula é determinada pelos poços vizinhos.

Dois conjuntos de células importam para qualquer consulta:

* **Conhecidas**: já visitadas, logo sem poço (evidência).
* **Fronteira**: células ainda desconhecidas vizinhas de alguma célula onde a
  brisa foi observada. Só elas têm a probabilidade alterada pela evidência.

Qualquer outra célula desconhecida é independente da evidência, então sua
probabilidade continua igual ao prior.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from src.core.models import Position


def _row_major(position: Position) -> tuple[int, int]:
    return (position.y, position.x)


@dataclass(frozen=True)
class PitProblem:
    """Evidências e rede de poços e brisas extraídas de uma `ProbabilisticKB`."""

    network: Any
    known: Mapping[Position, bool]  # célula -> há poço? (visitadas: False)
    breezes: Mapping[Position, bool]  # célula observada -> sentiu brisa?
    frontier: tuple[Position, ...]  # células desconhecidas ligadas à evidência

    @classmethod
    def from_kb(cls, kb: Any) -> "PitProblem":
        known = dict(kb.pit_evidence)
        breezes = dict(kb.breezes)
        network = kb.network
        frontier = {
            parent
            for observed in breezes
            for parent in network.breeze_parents[observed]
            if parent not in known
        }
        return cls(network, known, breezes, tuple(sorted(frontier, key=_row_major)))

    def prior(self, position: Position) -> float:
        return float(self.network.pit_priors[position])

    def breeze_likelihood(
        self, observed: Position, pits: Mapping[Position, bool]
    ) -> float:
        """P(brisa observada em `observed` | poços dados em `pits`)."""
        probability = self.network.breeze_probability(observed, pits)
        return probability if self.breezes[observed] else 1.0 - probability

    def trivial_answer(self, position: Position) -> float | None:
        """Resposta sem inferência: célula conhecida ou independente da evidência."""
        if position in self.known:
            return float(self.known[position])
        if position not in self.frontier:
            return self.prior(position)
        return None
