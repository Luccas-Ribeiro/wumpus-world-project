
"""Agente lógico do Mundo de Wumpus."""

from collections import deque

from src.agents.agent_base import Agent
from src.core.generator import START
from src.core.models import (
    Action,
    Direction,
    Percept,
    Position,
    neighbors,
)
from src.core.environment import DELTA, TURN_ORDER
from src.inference.base import LogicalEngine
from src.kb.logical_kb import LogicalKB, symbol_at


class LogicalAgent(Agent):
    """Agente que utiliza inferência lógica para explorar o mundo."""

    def __init__(
        self,
        engine: LogicalEngine,
        fallback: str = "conservative",
    ) -> None:
        if fallback not in ("conservative", "risky"):
            raise ValueError(
                "Fallback deve ser 'conservative' ou 'risky'."
            )

        self.name = "Agente Lógico"
        self.engine = engine
        self.fallback = fallback

        self.size = 0
        self.kb: LogicalKB | None = None

        self.position = START
        self.direction = Direction.NORTH

        self.visited: set[Position] = set()
        self.has_gold = False
        self.has_arrow = True
        self.wumpus_alive = True

        self.explanation = ""
        self.last_action: Action | None = None

    def reset(self, size: int) -> None:
        """Reinicia o agente para um novo mundo."""

        if size < 2:
            raise ValueError("O tamanho do mundo deve ser pelo menos 2.")

        self.size = size
        self.kb = LogicalKB(
            engine=self.engine,
            width=size,
            height=size,
        )

        self.position = START
        self.direction = Direction.NORTH

        self.visited = {START}
        self.has_gold = False
        self.has_arrow = True
        self.wumpus_alive = True

        self.explanation = ""
        self.last_action = None

    def act(self, percepts: list[Percept]) -> Action:
        """Atualiza a base de conhecimento e escolhe uma ação."""

        if self.kb is None:
            raise RuntimeError(
                "O agente precisa ser inicializado com reset()."
            )

        self.kb.tell(self.position, percepts)
        self.visited.add(self.position)

        if Percept.SCREAM in percepts:
            self.wumpus_alive = False

        if Percept.GLITTER in percepts and not self.has_gold:
            self.explanation = "O ouro foi encontrado. Pegando o ouro."
            return self._execute(Action.GRAB)

        if self.has_gold:
            return self._return_home()

        if self.has_arrow and self.wumpus_alive:
            shot_action = self._try_shoot()

            if shot_action is not None:
                return shot_action

        return self._explore()

    def _execute(self, action: Action) -> Action:
        """Atualiza o estado interno conforme a ação escolhida."""

        if action == Action.TURN_LEFT:
            index = TURN_ORDER.index(self.direction)
            self.direction = TURN_ORDER[
                (index - 1) % len(TURN_ORDER)
            ]

        elif action == Action.TURN_RIGHT:
            index = TURN_ORDER.index(self.direction)
            self.direction = TURN_ORDER[
                (index + 1) % len(TURN_ORDER)
            ]

        elif action == Action.FORWARD:
            dx, dy = DELTA[self.direction]

            destination = Position(
                self.position.x + dx,
                self.position.y + dy,
            )

            if (
                0 <= destination.x < self.size
                and 0 <= destination.y < self.size
            ):
                self.position = destination
                self.visited.add(destination)

        elif action == Action.GRAB:
            self.has_gold = True

        elif action == Action.SHOOT:
            self.has_arrow = False

        self.last_action = action
        return action

    def _is_safe(self, position: Position) -> bool:
        """Verifica se a posição é comprovadamente segura."""

        if position in self.visited:
            return True

        return self.kb.ask(position)

    def _is_known_danger(self, position: Position) -> bool:
        """Verifica se existe prova lógica de algum perigo na posição."""

        if self.kb.ask_sentence(symbol_at("P", position)):
            return True

        if self.wumpus_alive:
            if self.kb.ask_wumpus(position):
                return True

        return False

    def _safe_positions(self) -> set[Position]:
        """Retorna todas as posições comprovadamente seguras."""

        safe = set(self.visited)

        for y in range(self.size):
            for x in range(self.size):
                position = Position(x, y)

                if position in safe:
                    continue

                if self._is_safe(position):
                    safe.add(position)

        return safe

    def _search(
        self,
        targets: set[Position],
        allowed: set[Position],
    ) -> list[Action] | None:
        """
        Encontra o menor caminho considerando posição e orientação.

        Cada giro e cada movimento possuem custo unitário.
        Os destinos são terminais: a busca não continua depois de
        alcançar um deles.
        """

        if self.position in targets:
            return []

        initial_state = (self.position, self.direction)

        queue = deque([(initial_state, [])])
        visited_states = {initial_state}

        while queue:
            (position, direction), path = queue.popleft()

            if position in targets:
                return path

            direction_index = TURN_ORDER.index(direction)

            left_direction = TURN_ORDER[
                (direction_index - 1) % len(TURN_ORDER)
            ]

            right_direction = TURN_ORDER[
                (direction_index + 1) % len(TURN_ORDER)
            ]

            transitions = [
                (
                    (position, left_direction),
                    Action.TURN_LEFT,
                ),
                (
                    (position, right_direction),
                    Action.TURN_RIGHT,
                ),
            ]

            dx, dy = DELTA[direction]

            forward_position = Position(
                position.x + dx,
                position.y + dy,
            )

            if forward_position in allowed:
                transitions.append(
                    (
                        (forward_position, direction),
                        Action.FORWARD,
                    )
                )

            for next_state, action in transitions:
                if next_state in visited_states:
                    continue

                visited_states.add(next_state)

                queue.append(
                    (next_state, path + [action])
                )

        return None

    def _frontier(self, safe: set[Position]) -> set[Position]:
        """Identifica células desconhecidas adjacentes às seguras."""

        frontier = set()

        for position in safe:
            for adjacent in neighbors(position, self.size):
                if adjacent in safe:
                    continue

                if adjacent in self.visited:
                    continue

                if self._is_known_danger(adjacent):
                    continue

                frontier.add(adjacent)

        return frontier

    def _explore(self) -> Action:
        """Explora primeiro as posições comprovadamente seguras."""

        safe = self._safe_positions()

        unexplored_safe = safe - self.visited

        if unexplored_safe:
            candidates = []

            for target in unexplored_safe:
                path = self._search(
                    targets={target},
                    allowed=safe,
                )

                if path is not None:
                    candidates.append(
                        (len(path), target, path)
                    )

            if candidates:
                _, target, path = min(
                    candidates,
                    key=lambda item: item[0],
                )

                if path:
                    self.explanation = (
                        "Explorando uma posição comprovadamente "
                        f"segura em ({target.x}, {target.y})."
                    )
                    return self._execute(path[0])

        if self.fallback == "risky":
            risky_action = self._risky_exploration(safe)

            if risky_action is not None:
                return risky_action

        self.explanation = (
            "Não existem novas posições comprovadamente seguras "
            "para explorar. Retornando à saída."
        )

        return self._go_home(safe)

    def _risky_exploration(
        self,
        safe: set[Position],
    ) -> Action | None:
        """
        Permite alcançar uma célula desconhecida como destino final.

        O caminho até ela utiliza somente posições seguras. A célula
        desconhecida pode ser atravessada apenas no último movimento.
        """

        frontier = self._frontier(safe)

        if not frontier:
            return None

        candidates = []

        for target in frontier:
            path = self._search(
                targets={target},
                allowed=safe | {target},
            )

            if path is not None:
                candidates.append(
                    (len(path), target, path)
                )

        if not candidates:
            return None

        _, target, path = min(
            candidates,
            key=lambda item: item[0],
        )

        if not path:
            return None

        self.explanation = (
            "Fallback arriscado: explorando uma célula ainda "
            f"não comprovada como segura em ({target.x}, {target.y})."
        )

        return self._execute(path[0])

    def _return_home(self) -> Action:
        """Retorna à saída depois de encontrar o ouro."""

        safe = self._safe_positions()
        return self._go_home(safe)

    def _go_home(self, safe: set[Position]) -> Action:
        """Procura um caminho seguro até a posição inicial."""

        if self.position == START:
            self.explanation = (
                "De volta à saída. Saindo do mundo."
            )
            return self._execute(Action.CLIMB)

        path = self._search(
            targets={START},
            allowed=safe,
        )

        if path:
            self.explanation = (
                "Retornando à saída pela rota conhecida como segura."
            )
            return self._execute(path[0])

        self.explanation = (
            "Não foi encontrado um caminho comprovadamente seguro "
            "até a saída. Permanecendo na posição atual."
        )

        return self._execute(Action.TURN_LEFT)

    def _try_shoot(self) -> Action | None:
        """Atira somente quando a posição do Wumpus é provada na linha."""

        dx, dy = DELTA[self.direction]
        position = self.position

        while True:
            position = Position(
                position.x + dx,
                position.y + dy,
            )

            if not (
                0 <= position.x < self.size
                and 0 <= position.y < self.size
            ):
                break

            if self.kb.ask_wumpus(position):
                self.explanation = (
                    "Wumpus comprovado na linha de tiro em "
                    f"({position.x}, {position.y}). Atirando."
                )
                return self._execute(Action.SHOOT)

        return None