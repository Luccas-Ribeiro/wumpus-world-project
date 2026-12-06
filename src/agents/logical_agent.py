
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


AIM_TURN_BUDGET = 4


class LogicalAgent(Agent):
    """Agente que utiliza inferência lógica para explorar o mundo."""

    name = "Agente Lógico"

    def __init__(
        self,
        engine: LogicalEngine,
        fallback: str = "conservative",
    ) -> None:
        if fallback not in ("conservative", "risky"):
            raise ValueError(
                "Fallback deve ser 'conservative' ou 'risky'."
            )

        self.engine = engine
        self.fallback = fallback

        self.size = 0
        self.kb: LogicalKB | None = None

        self.position = START
        self.direction = Direction.NORTH

        self.visited: set[Position] = set()
        self._known_no_pit: set[Position] = set()
        self._breeze_cells: set[Position] = set()
        self.has_gold = False
        self.has_arrow = True
        self.wumpus_alive = True
        self._aim_turns_left = AIM_TURN_BUDGET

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
        self._known_no_pit = {START}
        self._breeze_cells = set()
        self.has_gold = False
        self.has_arrow = True
        self.wumpus_alive = True
        self._aim_turns_left = AIM_TURN_BUDGET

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
        self._known_no_pit.add(self.position)
        if Percept.BREEZE in percepts:
            self._breeze_cells.add(self.position)
        else:
            self._known_no_pit.update(neighbors(self.position, self.size))

        if Percept.SCREAM in percepts:
            self.wumpus_alive = False

        if Percept.GLITTER in percepts and not self.has_gold:
            self.explanation = "O ouro foi encontrado. Pegando o ouro."
            return self._execute(Action.GRAB)

        if self.has_gold:
            return self._return_home()

        if self.has_arrow and self.wumpus_alive and self.kb.can_prove_wumpus():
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
                self._known_no_pit.add(destination)

        elif action == Action.GRAB:
            self.has_gold = True

        elif action == Action.SHOOT:
            self.has_arrow = False

        self.last_action = action
        return action

    def _is_safe(self, position: Position) -> bool:
        """Verifica se a posição é comprovadamente segura no turno atual.

        A célula atual é sempre segura. Células já visitadas são livres de poço,
        mas enquanto o Wumpus estiver vivo e puder se mover, a KB precisa ser
        reconsultada para confirmar que o Wumpus não se deslocou para elas.
        """
        if position == self.position:
            return True

        if not self.wumpus_alive and position in self.visited:
            return True

        if self.kb.ask(position):
            self._known_no_pit.add(position)
            return True

        return False

    def _is_known_danger(self, position: Position) -> bool:
        """Verifica se existe prova lógica de algum perigo na posição."""

        if self.kb.ask_sentence(symbol_at("P", position)):
            return True

        if self.wumpus_alive:
            if self.kb.ask_wumpus(position):
                return True

        return False

    def _safe_positions(self) -> set[Position]:
        """Expande a partir da posição atual todas as células alcançáveis seguras."""
        safe: set[Position] = {self.position}
        checked: set[Position] = {self.position}
        queue: deque[Position] = deque([self.position])

        while queue:
            current = queue.popleft()
            for adjacent in neighbors(current, self.size):
                if adjacent in checked:
                    continue
                checked.add(adjacent)
                if self._is_safe(adjacent):
                    safe.add(adjacent)
                    queue.append(adjacent)

        return safe

    def _search(
        self,
        targets: set[Position],
        allowed: set[Position],
        expandable: set[Position] | None = None,
    ) -> tuple[Position, list[Action]] | None:
        """Encontra o menor caminho até o destino mais próximo considerando orientação.

        Cada giro e cada movimento possuem custo unitário.
        Os destinos são terminais: a busca não continua depois de alcançar um deles.
        Empates de distância são resolvidos deterministicamente por `(y, x)`.
        """
        if self.position in targets:
            return (self.position, [])

        can_expand = allowed if expandable is None else expandable
        initial_state = (self.position, self.direction)

        queue: deque[tuple[tuple[Position, Direction], list[Action]]] = deque(
            [(initial_state, [])]
        )
        visited_states = {initial_state}
        best_depth: int | None = None
        best_matches: list[tuple[Position, list[Action]]] = []

        while queue:
            (position, direction), path = queue.popleft()

            if best_depth is not None and len(path) > best_depth:
                break

            if position in targets:
                best_depth = len(path)
                best_matches.append((position, path))
                continue

            if position not in can_expand and position != self.position:
                continue

            direction_index = TURN_ORDER.index(direction)
            left_direction = TURN_ORDER[(direction_index - 1) % len(TURN_ORDER)]
            right_direction = TURN_ORDER[(direction_index + 1) % len(TURN_ORDER)]

            transitions = [
                ((position, left_direction), Action.TURN_LEFT),
                ((position, right_direction), Action.TURN_RIGHT),
            ]

            dx, dy = DELTA[direction]
            forward_position = Position(position.x + dx, position.y + dy)

            if forward_position in allowed:
                transitions.append(((forward_position, direction), Action.FORWARD))

            for next_state, action in transitions:
                if next_state in visited_states:
                    continue
                visited_states.add(next_state)
                queue.append((next_state, path + [action]))

        if not best_matches:
            return None

        return min(best_matches, key=lambda item: (item[0].y, item[0].x))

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
            result = self._search(targets=unexplored_safe, allowed=safe)

            if result is not None:
                target, path = result
                if path:
                    self.explanation = (
                        "Explorando uma posição comprovadamente "
                        f"segura em ({target.x}, {target.y})."
                    )
                    return self._execute(path[0])

        # Com Wumpus móvel (ex.: k=1), células já provadas sem poço podem ter
        # saído de `safe` por estarem a distância > 1. Antes de arriscar ou desistir,
        # avança passo a passo por `safe` na direção delas para revalidá-las.
        unexplored_no_pit = self._known_no_pit - self.visited
        if unexplored_no_pit:
            distances = self._distances_to(
                unexplored_no_pit,
                self.visited | self._known_no_pit | safe,
            )
            current_dist = distances.get(self.position)
            if current_dist is not None:
                closer_safe = {
                    pos
                    for pos in safe
                    if distances.get(pos, current_dist) < current_dist
                }
                if closer_safe:
                    step_result = self._search(targets=closer_safe, allowed=safe)
                    if step_result is not None and step_result[1]:
                        self.explanation = (
                            "Avançando por célula segura em direção a área "
                            "já provada livre de poço."
                        )
                        return self._execute(step_result[1][0])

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
        """Permite alcançar uma célula desconhecida como destino final.

        O caminho até ela utiliza somente posições seguras. A célula
        desconhecida pode ser atravessada apenas no último movimento.
        Prioriza células já provadas livres de poço e, em seguida, células
        adjacentes ao menor número de brisas observadas.
        """
        frontier = self._frontier(safe)

        if not frontier:
            return None

        preferred = frontier & self._known_no_pit
        if not preferred:
            breeze_counts = {
                cell: sum(
                    1
                    for adjacent in neighbors(cell, self.size)
                    if adjacent in self._breeze_cells
                )
                for cell in frontier
            }
            min_breezes = min(breeze_counts.values())
            preferred = {
                cell
                for cell, count in breeze_counts.items()
                if count == min_breezes
            }

        result = self._search(
            targets=preferred,
            allowed=safe | preferred,
            expandable=safe,
        )

        if result is None:
            return None

        target, path = result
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

    def _distances_to(
        self,
        targets: set[Position],
        passable: set[Position],
    ) -> dict[Position, int]:
        """Calcula a distância em passos até `targets` passando apenas por `passable`."""
        roots = [pos for pos in targets if pos in passable]
        if not roots:
            return {}
        distances: dict[Position, int] = {pos: 0 for pos in roots}
        queue: deque[Position] = deque(roots)
        while queue:
            current = queue.popleft()
            next_dist = distances[current] + 1
            for adjacent in neighbors(current, self.size):
                if adjacent in passable and adjacent not in distances:
                    distances[adjacent] = next_dist
                    queue.append(adjacent)
        return distances

    def _go_home(self, safe: set[Position]) -> Action:
        """Procura um caminho seguro até a posição inicial."""

        if self.position == START:
            self.explanation = (
                "De volta à saída. Saindo do mundo."
            )
            return self._execute(Action.CLIMB)

        result = self._search(targets={START}, allowed=safe)

        if result is not None and result[1]:
            self.explanation = (
                "Retornando à saída pela rota conhecida como segura."
            )
            return self._execute(result[1][0])

        # Com Wumpus móvel (ex.: k=1), START pode estar fora de `safe` por estar a
        # distância > 1. Nesse caso, avança passo a passo por células em `safe` que
        # reduzem estritamente a distância até START pelo grafo de células visitadas.
        distances = self._distances_to({START}, self.visited | safe)
        current_dist = distances.get(self.position)
        if current_dist is not None:
            closer_safe = {
                pos
                for pos in safe
                if distances.get(pos, current_dist) < current_dist
            }
            if closer_safe:
                step_result = self._search(targets=closer_safe, allowed=safe)
                if step_result is not None and step_result[1]:
                    self.explanation = (
                        "Avançando por célula comprovadamente segura "
                        "em direção à saída."
                    )
                    return self._execute(step_result[1][0])

        self.explanation = (
            "Não foi encontrado um caminho comprovadamente seguro "
            "até a saída. Permanecendo na posição atual."
        )

        return self._execute(Action.TURN_LEFT)

    def _turn_toward(self, target: Direction) -> Action:
        """Primeiro giro da menor sequência de `self.direction` até `target`."""
        diff = (TURN_ORDER.index(target) - TURN_ORDER.index(self.direction)) % 4
        return Action.TURN_LEFT if diff == 3 else Action.TURN_RIGHT

    def _try_shoot(self) -> Action | None:
        """Atira quando o Wumpus é provado na linha de tiro, ou gira para mirar."""
        if not self.has_arrow or not self.wumpus_alive:
            return None

        current_idx = TURN_ORDER.index(self.direction)
        # Verifica na ordem: frente (0 giros), direita/esquerda (1 giro), trás (2 giros).
        ordered_offsets = (0, 1, 3, 2)

        for offset in ordered_offsets:
            direction = TURN_ORDER[(current_idx + offset) % len(TURN_ORDER)]
            dx, dy = DELTA[direction]
            position = self.position

            while True:
                position = Position(position.x + dx, position.y + dy)
                if not (0 <= position.x < self.size and 0 <= position.y < self.size):
                    break

                if self.kb.ask_wumpus(position):
                    if direction == self.direction:
                        self.explanation = (
                            "Wumpus comprovado na linha de tiro em "
                            f"({position.x}, {position.y}). Atirando."
                        )
                        return self._execute(Action.SHOOT)

                    if self._aim_turns_left <= 0:
                        return None

                    self._aim_turns_left -= 1
                    self.explanation = (
                        f"Wumpus comprovado em ({position.x}, {position.y}). "
                        "Girando para mirar."
                    )
                    return self._execute(self._turn_toward(direction))

        return None