"""Base proposicional do Mundo de Wumpus em forma normal conjuntiva."""

from dataclasses import dataclass
from itertools import combinations
from typing import Self

from src.core.models import Position, neighbors
from src.inference.base import LogicalEngine
from src.kb.kb_base import KnowledgeBase


@dataclass(frozen=True, slots=True)
class Literal:
    """Um símbolo proposicional que pode ser negado com ~."""

    symbol: str
    negated: bool = False

    @classmethod
    def at(cls, prefix: str, position: Position) -> Self:
        return cls(f"{prefix}_{position.x}_{position.y}")

    def __invert__(self) -> "Literal":
        return Literal(self.symbol, not self.negated)


type Clause = frozenset[Literal]


class LogicalKB(KnowledgeBase[bool, LogicalEngine]):
    """Guarda os axiomas da grade e os fatos observados para o motor lógico."""

    def __init__(self, engine: LogicalEngine, width: int, height: int | None = None) -> None:
        super().__init__(engine, width, height)
        self._pit_axioms = self._adjacency_axioms("B", "P")
        self._stench_axioms = self._adjacency_axioms("S", "W")

        wumpus = tuple(Literal.at("W", position) for position in self._positions)
        no_wumpus = tuple(~literal for literal in wumpus)
        # Uma disjunção exige ao menos um Wumpus. Cada par de negações exclui dois.
        self._alive_axioms = (frozenset(wumpus),) + tuple(
            frozenset(pair) for pair in combinations(no_wumpus, 2)
        )
        self._dead_axioms = tuple(frozenset((literal,)) for literal in no_wumpus)

    def _adjacency_axioms(self, percept: str, hazard: str) -> tuple[Clause, ...]:
        clauses: list[Clause] = []
        for position in self._positions:
            signal = Literal.at(percept, position)
            adjacent = tuple(
                Literal.at(hazard, cell) for cell in neighbors(position, self.width, self.height)
            )
            clauses.append(frozenset((~signal, *adjacent)))
            clauses.extend(frozenset((signal, ~literal)) for literal in adjacent)
        return tuple(clauses)

    def _observation_facts(
        self,
        hazard: str,
        safe_positions: set[Position],
        percept: str,
        observations: dict[Position, bool],
    ) -> tuple[Clause, ...]:
        facts = [
            frozenset((~Literal.at(hazard, position),))
            for position in self._positions
            if position in safe_positions
        ]
        for position, present in observations.items():
            signal = Literal.at(percept, position)
            facts.append(frozenset((signal if present else ~signal,)))
        return tuple(facts)

    @property
    def clauses(self) -> tuple[Clause, ...]:
        """Cláusulas dos poços e do estado atual do Wumpus."""
        pit_facts = self._observation_facts("P", self._visited, "B", self._breezes)
        wumpus_facts = self._observation_facts("W", self._wumpus_safe, "S", self._stenches)
        wumpus_axioms = self._alive_axioms if self._wumpus_alive else self._dead_axioms
        return self._pit_axioms + pit_facts + self._stench_axioms + wumpus_axioms + wumpus_facts

    def ask(self, position: Position) -> bool:
        """Consulta se a posição é provadamente livre de poço e Wumpus."""
        self._validate_position(position)
        return self._engine.entails(self, position)
