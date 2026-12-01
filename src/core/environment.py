"""Contrato do ambiente"""

import random
from abc import ABC, abstractmethod
from enum import Enum

from src.core.config import WorldConfig
from src.core.generator import START, WorldLayout, generate_layout, has_safe_path
from src.core.models import Action, Direction, Percept, Position
from src.core.percepts import neighbors, percepts_at

ACTION_COST = -1
ARROW_COST = -10
GOLD_REWARD = 1000
DEATH_PENALTY = -1000

TURN_ORDER = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]
DELTA = {
    Direction.NORTH: (0, 1),
    Direction.EAST: (1, 0),
    Direction.SOUTH: (0, -1),
    Direction.WEST: (-1, 0)
}

class Outcome(Enum):
    """Como o episódio terminou"""

    WIN = "win"
    FELL_IN_PIT = "pit"
    EATEN_BY_WUMPUS = "wumpus"
    LEFT_WITHOUT_GOLD = "left_without_gold"


class Environment(ABC):
    """Mundo de Wumpus parcialmente observável"""

    @abstractmethod
    def reset(self, config: WorldConfig) -> None:
       """Gera um novo mundo a partir da configuração."""


    @abstractmethod
    def step(self, action: Action) -> list[Percept]:
        """Aplica uma ação e devolve as percepções do novo estado.

        Também é o ponto em que o Wumpus pode se mover.
        """


    @abstractmethod
    def agent_position(self) -> Position:
        """Posição atual do agente."""


    @abstractmethod
    def is_over(self) -> bool:
        """True quando o epsódio terminou (com vitória, morte ou saída)."""


    @abstractmethod
    def score(self) -> int:
        """Pontuação acumulada até o momento."""


    @abstractmethod
    def arrows_left(self) -> int:
        """Flechas restantes (máximo 1)."""


class WumpusEnvironment(Environment):
    """Implementação do mundo de Wumpus."""

    def __init__(self) -> None:
        self._layout: WorldLayout | None = None
        self._pos: Position = START
        self._dir: Direction = Direction.NORTH
        self._has_gold: bool = False
        self._arrows: int = 1
        self._size: int = 0
        self._wumpus_pos: Position | None = None
        self._score: int = 0
        self._outcome: Outcome | None = None
        self._last_percepts: list[Percept] = []
        self._turns: int = 0
        self._k: int = 1
        self._move_rng: random.Random | None = None

    @property
    def _world(self) -> WorldLayout:
        """Layout do mundo atual. Exige que reset() tenha sido chamado."""
        if self._layout is None:
            raise RuntimeError("chame reset() antes de usar o ambiente")
        return self._layout

    # ---- contrato ----

    def reset(self, config: WorldConfig) -> None:
        self._layout = generate_layout(config)
        self._size = config.size
        self._pos = START
        self._dir = Direction.NORTH
        self._has_gold = False
        self._arrows = 1
        self._wumpus_pos = self._world.wumpus
        self._score = 0
        self._outcome = None
        self._turns = 0
        self._k = config.wumpus_move_every
        self._move_rng = random.Random(f"wumpus-{config.seed}")
        self._last_percepts = self._compute_percepts(screamed=False)

    def step(self, action: Action) -> list[Percept]:
        _ = self._world  # falha cedo se reset() não foi chamado
        if self.is_over():
            raise RuntimeError("o episódio já terminou; chame reset() antes de agir")

        self._score += ACTION_COST
        screamed = False

        if action is Action.FORWARD:
            self._forward()
        elif action is Action.TURN_LEFT:
            self._dir = TURN_ORDER[(TURN_ORDER.index(self._dir) - 1) % 4]
        elif action is Action.TURN_RIGHT:
            self._dir = TURN_ORDER[(TURN_ORDER.index(self._dir) + 1) % 4]
        elif action is Action.GRAB:
            if self._pos == self._world.gold:
                self._has_gold = True
        elif action is Action.SHOOT:
            screamed = self._shoot()
        elif action is Action.CLIMB:
            self._climb()

        wumpus_moved = False
        if not self.is_over():
            self._turns += 1
            if self._turns % self._k == 0:
                wumpus_moved = self._move_wumpus()

        self._last_percepts = self._compute_percepts(screamed, wumpus_moved)
        return list(self._last_percepts)

    def agent_position(self) -> Position:
        return self._pos

    def is_over(self) -> bool:
        return self._outcome is not None

    def score(self) -> int:
        return self._score

    def arrows_left(self) -> int:
        return self._arrows

    # ---- acesso extra (GUI, benchmark) ----

    def percepts(self) -> list[Percept]:
        """Percepções do estado atual, sem executar ação."""
        return list(self._last_percepts)

    def direction(self) -> Direction:
        return self._dir

    def has_gold(self) -> bool:
        return self._has_gold

    def outcome(self) -> Outcome | None:
        return self._outcome

    def layout(self) -> WorldLayout:
        """Layout estático do mundo atual (somente leitura para GUI/benchmark)."""
        return self._world

    def wumpus_position(self) -> Position | None:
        """Posição atual do Wumpus vivo, ou None se ele foi morto."""
        return self._wumpus_pos

    def turns(self) -> int:
        """Quantidade de turnos concluídos até o momento."""
        return self._turns
      
    def has_safe_path(self) -> bool:
        """Indica se há caminho seguro até o ouro considerando a posição atual do Wumpus."""
        return has_safe_path(self._world, self._wumpus_pos)

    # ---- regras internas ----

    def _in_grid(self, p: Position) -> bool:
        return 0 <= p.x < self._size and 0 <= p.y < self._size

    def _forward(self) -> None:
        dx, dy = DELTA[self._dir]
        target = Position(self._pos.x + dx, self._pos.y + dy)

        if not self._in_grid(target):
            return

        self._pos = target

        if target in self._world.pits:
            self._score += DEATH_PENALTY
            self._outcome = Outcome.FELL_IN_PIT
        elif self._wumpus_pos is not None and target == self._wumpus_pos:
            self._score += DEATH_PENALTY
            self._outcome = Outcome.EATEN_BY_WUMPUS

    def _shoot(self) -> bool:
        """Dispara a flecha. Devolve True se matou o Wumpus."""
        if self._arrows == 0:
            return False

        self._arrows -= 1
        self._score += ARROW_COST

        dx, dy = DELTA[self._dir]
        x, y = self._pos.x, self._pos.y
        while True:
            x += dx
            y += dy
            cell = Position(x, y)
            if not self._in_grid(cell):
                return False
            if self._wumpus_pos is not None and cell == self._wumpus_pos:
                self._wumpus_pos = None  # Wumpus morto
                return True

    def _move_wumpus(self) -> bool:
        """Move o Wumpus e indica se ele mudou de posição."""
        if self._wumpus_pos is None or self._move_rng is None:
            return False

        options = [p for p in neighbors(self._wumpus_pos, self._size) if p not in self._world.pits]
        if not options:
            return False

        self._wumpus_pos = self._move_rng.choice(options)

        if self._wumpus_pos == self._pos:
            self._score += DEATH_PENALTY
            self._outcome = Outcome.EATEN_BY_WUMPUS

        return True

    def _climb(self) -> None:
        """Sai da caverna. Só tem efeito na célula inicial."""
        if self._pos != START:
            return
        if self._has_gold:
            self._score += GOLD_REWARD
            self._outcome = Outcome.WIN
        else:
            self._outcome = Outcome.LEFT_WITHOUT_GOLD

    def _compute_percepts(self, screamed: bool, wumpus_moved: bool = False) -> list[Percept]:
        if self.is_over():
            return []

        percepts = percepts_at(self._world, self._pos, self._wumpus_pos, screamed)
        if wumpus_moved:
            percepts.append(Percept.WUMPUS_MOVED)

        # Depois de pegar o ouro, o brilho some.
        if self._has_gold:
            percepts = [p for p in percepts if p is not Percept.GLITTER]

        return percepts
