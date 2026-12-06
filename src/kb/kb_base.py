"""Contrato e memória de percepções das bases de conhecimento."""

from abc import ABC, abstractmethod

from src.core.generator import START
from src.core.models import Percept, Position, neighbors


class KnowledgeBase[R, Engine = object](ABC):
    """Base de conhecimento com TELL e ASK e um motor de inferência injetado."""

    def __init__(self, engine: Engine, width: int, height: int | None = None) -> None:
        self._engine = engine
        self.width = width
        self.height = width if height is None else height
        if self.width < 1 or self.height < 1 or self.width * self.height < 2:
            raise ValueError("a grade deve ter dimensões positivas e pelo menos duas células")

        self._positions = tuple(
            Position(x, y) for y in range(self.height) for x in range(self.width)
        )
        self._version = 0
        self._reset_evidence()

    @property
    def version(self) -> int:
        """Versão monotônica incrementada a cada `tell()` ou `reset()`."""
        return self._version

    def _reset_evidence(self) -> None:
        self._visited = {START}
        self._breezes: dict[Position, bool] = {}
        self._stenches: dict[Position, bool] = {}
        self._wumpus_safe = {START}
        self._wumpus_alive = True
        self._version += 1

    def can_prove_wumpus(self) -> bool:
        """Indica se há evidência capaz de provar a posição exata do Wumpus.

        Retorna False quando o Wumpus está morto ou quando não há fedor ativo e
        restam ao menos duas células não descartadas por observação direta
        (caso em que existem >= 2 modelos distintos e `KB ⊭ W_x_y` para toda célula).
        """
        if not self._wumpus_alive:
            return False
        if any(self._stenches.values()):
            return True

        no_stench_neighbors: set[Position] = set()
        for pos, present in self._stenches.items():
            if not present:
                no_stench_neighbors.update(neighbors(pos, self.width, self.height))

        candidates = 0
        for pos in self._positions:
            if pos in self._wumpus_safe or pos in no_stench_neighbors:
                continue
            candidates += 1
            if candidates >= 2:
                return False
        return True

    def _validate_position(self, position: Position) -> None:
        if not (0 <= position.x < self.width and 0 <= position.y < self.height):
            raise ValueError(f"posição fora da grade: {position}")

    def tell(self, position: Position, percepts: list[Percept]) -> None:
        """Registra uma observação em uma célula ocupada pelo agente vivo."""
        self._validate_position(position)
        self._visited.add(position)
        self._breezes[position] = Percept.BREEZE in percepts

        killed = Percept.SCREAM in percepts
        if killed or Percept.WUMPUS_MOVED in percepts:
            self._stenches.clear()
            self._wumpus_safe.clear()
        if killed:
            self._wumpus_alive = False
        if self._wumpus_alive:
            self._stenches[position] = Percept.STENCH in percepts
            self._wumpus_safe.add(position)
        self._version += 1

    @abstractmethod
    def ask(self, position: Position) -> R:
        """Consulta o motor sobre a posição e devolve a resposta da base."""

    def reset(self) -> None:
        """Restaura as evidências iniciais para um novo episódio."""
        self._reset_evidence()
