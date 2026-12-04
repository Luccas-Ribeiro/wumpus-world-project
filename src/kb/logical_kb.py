"""Base proposicional do Mundo de Wumpus representada com SymPy."""

from itertools import combinations

from sympy import And, Equivalent, Not, Or, Symbol
from sympy.logic.boolalg import Boolean

from src.core.models import Position, neighbors
from src.inference.base import LogicalEngine
from src.kb.kb_base import KnowledgeBase


def symbol_at(prefix: str, position: Position) -> Symbol:
    """Cria um símbolo proposicional no formato `PREFIX_x_y`."""
    return Symbol(f"{prefix}_{position.x}_{position.y}")


class LogicalKB(KnowledgeBase[bool, LogicalEngine]):
    """Guarda os axiomas da grade e os fatos observados em sentenças SymPy."""

    def __init__(self, engine: LogicalEngine, width: int, height: int | None = None) -> None:
        super().__init__(engine, width, height)
        self._pit_axioms = self._adjacency_axioms("B", "P")
        self._stench_axioms = self._adjacency_axioms("S", "W")

        wumpus = tuple(symbol_at("W", position) for position in self._positions)
        # Uma disjunção exige ao menos um Wumpus. Cada par negado exclui dois.
        self._alive_axioms: tuple[Boolean, ...] = (Or(*wumpus),) + tuple(
            Or(Not(first), Not(second)) for first, second in combinations(wumpus, 2)
        )
        self._dead_axioms: tuple[Boolean, ...] = tuple(Not(literal) for literal in wumpus)

    def _adjacency_axioms(self, percept: str, hazard: str) -> tuple[Boolean, ...]:
        axioms: list[Boolean] = []
        for position in self._positions:
            signal = symbol_at(percept, position)
            adjacent = tuple(
                symbol_at(hazard, cell) for cell in neighbors(position, self.width, self.height)
            )
            axioms.append(Equivalent(signal, Or(*adjacent)))
        return tuple(axioms)

    def _observation_facts(
        self,
        hazard: str,
        safe_positions: set[Position],
        percept: str,
        observations: dict[Position, bool],
    ) -> tuple[Boolean, ...]:
        facts: list[Boolean] = [
            Not(symbol_at(hazard, position))
            for position in self._positions
            if position in safe_positions
        ]
        for position, present in observations.items():
            signal = symbol_at(percept, position)
            facts.append(signal if present else Not(signal))
        return tuple(facts)

    @property
    def pit_sentences(self) -> tuple[Boolean, ...]:
        """Sentenças estáticas sobre poços e brisas."""
        pit_facts = self._observation_facts("P", self._visited, "B", self._breezes)
        return self._pit_axioms + pit_facts

    @property
    def wumpus_sentences(self) -> tuple[Boolean, ...]:
        """Sentenças revisáveis sobre o estado atual do Wumpus e fedores."""
        wumpus_facts = self._observation_facts("W", self._wumpus_safe, "S", self._stenches)
        wumpus_axioms = self._alive_axioms if self._wumpus_alive else self._dead_axioms
        return self._stench_axioms + wumpus_axioms + wumpus_facts

    @property
    def sentences(self) -> tuple[Boolean, ...]:
        """Todas as sentenças proposicionais da base de conhecimento."""
        return self.pit_sentences + self.wumpus_sentences

    def ask_sentence(self, query: Boolean) -> bool:
        """Consulta se a base implica logicamente a sentença `query`."""
        return self._engine.entails(self, query)

    def ask(self, position: Position) -> bool:
        """Consulta se a posição é provadamente livre de poço e Wumpus."""
        self._validate_position(position)
        safe_query = And(Not(symbol_at("P", position)), Not(symbol_at("W", position)))
        return self.ask_sentence(safe_query)

    def ask_wumpus(self, position: Position) -> bool:
        """Consulta se a base prova que o Wumpus está na posição."""
        self._validate_position(position)
        return self.ask_sentence(symbol_at("W", position))
