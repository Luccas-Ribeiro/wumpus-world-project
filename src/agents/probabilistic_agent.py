"""Agente probabilístico (6.7).

A cada passo o agente registra as percepções na `ProbabilisticKB`, pergunta ao
motor a probabilidade de poço em cada célula e escolhe a célula de menor risco.

Política de decisão (documentada porque é uma escolha de projeto):

1. **Ouro:** se brilha, pega. Com o ouro, volta ao início pelas células
   visitadas e sai.
2. **Flecha:** atira quando a probabilidade de o Wumpus estar na linha de tiro
   (soma das probabilidades das células à frente) passa de `shoot_threshold`.
   Se precisa girar antes, gira, mas só até `AIM_TURN_BUDGET` giros por
   episódio. Com o Wumpus em movimento, a evidência pode caducar durante o giro.
3. **Exploração:** os candidatos são as células desconhecidas vizinhas de uma
   célula visitada. Só entram os que têm risco combinado (poço ou Wumpus) menor
   ou igual a `risk_threshold`. Entre eles vence o de menor custo esperado:

       passos até a célula + 1000 · risco da célula

   (1000 é a penalidade de morte, então um risco de 1% custa o mesmo que 10
   passos.) O agente se compromete com o alvo escolhido até chegar a ele ou
   até o risco do alvo passar do limiar, o que evita oscilar entre alvos.
4. **Fallback:** se nenhum candidato é aceitável, volta ao início e sai da
   caverna, sem arriscar a vida. Isso troca a chance do ouro por não perder 1000.

O agente caminha apenas por células já visitadas, que são seguras. O ambiente
não informa batidas na parede, mas o agente conhece o tamanho da grade e acerta
a própria posição por *dead reckoning*, sem acessar o ambiente.
"""

import heapq
from collections.abc import Mapping

from src.agents.agent_base import Agent
from src.core.config import DEFAULT_PIT_RATIO
from src.core.environment import DEATH_PENALTY, DELTA, TURN_ORDER
from src.core.generator import START
from src.core.models import Action, Direction, Percept, Position
from src.inference.base import ProbabilisticEngine
from src.inference.probabilistic import DEFAULT_PROBABILISTIC_ENGINE, create_probabilistic_engine
from src.kb.probabilistic_kb import ProbabilisticKB

DEFAULT_RISK_THRESHOLD = 0.35
DEFAULT_SHOOT_THRESHOLD = 0.5
AIM_TURN_BUDGET = 3
DEATH_PENALTY_WEIGHT = -DEATH_PENALTY  # custo em pontos de morrer, usado como peso do risco

_State = tuple[Position, Direction]


def _row_major(position: Position) -> tuple[int, int]:
    return (position.y, position.x)


def _turn_toward(current: Direction, target: Direction) -> Action:
    """Primeiro giro da menor sequência de `current` até `target` (diferentes)."""
    diff = (TURN_ORDER.index(target) - TURN_ORDER.index(current)) % 4
    return Action.TURN_LEFT if diff == 3 else Action.TURN_RIGHT


class ProbabilisticAgent(Agent):
    """Escolhe sempre a célula de menor risco, com limiar de risco configurável."""

    name = "Agente Probabilístico"

    def __init__(
        self,
        engine: ProbabilisticEngine | None = None,
        *,
        risk_threshold: float = DEFAULT_RISK_THRESHOLD,
        shoot_threshold: float = DEFAULT_SHOOT_THRESHOLD,
        pit_prior: float = DEFAULT_PIT_RATIO,
    ) -> None:
        if not 0.0 <= risk_threshold <= 1.0:
            raise ValueError("o limiar de risco deve estar entre 0 e 1")
        if not 0.0 < shoot_threshold <= 1.0:
            raise ValueError("o limiar de tiro deve estar entre 0 (exclusivo) e 1")
        self._engine = engine or create_probabilistic_engine(DEFAULT_PROBABILISTIC_ENGINE)
        self._risk_threshold = risk_threshold
        self._shoot_threshold = shoot_threshold
        self._pit_prior = pit_prior
        self._size = 0
        self.reset(0)

    # ---- contrato Agent ----

    def reset(self, size: int) -> None:
        self._size = size
        self._position = START
        self._direction = Direction.NORTH
        self._has_gold = False
        self._has_arrow = True
        self._aim_turns_left = AIM_TURN_BUDGET
        self._target: Position | None = None
        self._explanation = ""
        self._kb: ProbabilisticKB | None = None
        self._pit_risks: dict[Position, float] = {}
        self._wumpus_risks: dict[Position, float] = {}
        if size > 0:
            self._kb = ProbabilisticKB(self._engine, size, pit_prior=self._pit_prior)
            self._compute_risks()

    def observe(self, percepts: list[Percept]) -> None:
        """Registra as percepções da célula atual na KB e recalcula os riscos sem agir."""
        kb = self._require_kb()
        kb.tell(self._position, percepts)
        self._compute_risks()

    def act(self, percepts: list[Percept]) -> Action:
        self.observe(percepts)
        action = self._decide(percepts)
        self._apply(action)
        return action

    # ---- consulta (GUI e testes) ----

    @property
    def engine(self) -> ProbabilisticEngine:
        return self._engine

    @property
    def explanation(self) -> str:
        """Resumo da última decisão, para o log da GUI."""
        return self._explanation

    def risk_map(self) -> dict[Position, float]:
        """P(poço) em todas as células, na última atualização. Alimenta o heatmap."""
        return dict(self._pit_risks)

    def wumpus_risk_map(self) -> dict[Position, float]:
        """P(Wumpus) em todas as células, só com a evidência mais recente."""
        return dict(self._wumpus_risks)

    def cell_risk(self, position: Position) -> float:
        """Risco combinado de morrer ao entrar na célula: poço ou Wumpus."""
        pit = self._pit_risks.get(position, 0.0)
        wumpus = self._wumpus_risks.get(position, 0.0)
        return 1.0 - (1.0 - pit) * (1.0 - wumpus)

    # ---- decisão ----

    def _require_kb(self) -> ProbabilisticKB:
        if self._kb is None:
            raise RuntimeError("chame reset(size) antes de act()")
        return self._kb

    def _compute_risks(self) -> None:
        kb = self._require_kb()
        self._pit_risks = kb.pit_probabilities()
        self._wumpus_risks = kb.wumpus_probabilities()

    def _decide(self, percepts: list[Percept]) -> Action:
        if Percept.GLITTER in percepts and not self._has_gold:
            self._explanation = "Brilho: pegar o ouro"
            return Action.GRAB

        if self._has_gold:
            return self._go_home("Com o ouro, voltar ao início")

        shot = self._aim_and_shoot()
        if shot is not None:
            return shot

        candidate = self._choose_target()
        if candidate is not None:
            target, actions, cost = candidate
            self._explanation = (
                f"Alvo ({target.x},{target.y}) · risco {self.cell_risk(target):.0%} "
                f"(poço {self._pit_risks[target]:.0%}, Wumpus {self._wumpus_risks[target]:.0%}) "
                f"· custo esperado {cost:.0f}"
            )
            return actions[0]

        return self._go_home(
            f"Nenhuma célula com risco ≤ {self._risk_threshold:.0%}: voltar e sair"
        )

    def _go_home(self, reason: str) -> Action:
        if self._position == START:
            self._explanation = f"{reason}: sair da caverna"
            return Action.CLIMB
        route = self._search({START}).get(START)
        if route is None:
            # Não deveria acontecer: o caminho de volta passa só por células visitadas.
            self._explanation = f"{reason}: sem rota de volta, tentar sair"
            return Action.CLIMB
        self._explanation = reason
        return route[1][0]

    def _aim_and_shoot(self) -> Action | None:
        kb = self._require_kb()
        if not self._has_arrow or not kb.wumpus_alive:
            return None

        ray_risk: dict[Direction, float] = {}
        for direction in TURN_ORDER:
            dx, dy = DELTA[direction]
            total = 0.0
            x, y = self._position.x + dx, self._position.y + dy
            while 0 <= x < self._size and 0 <= y < self._size:
                total += self._wumpus_risks[Position(x, y)]
                x, y = x + dx, y + dy
            ray_risk[direction] = total

        best = max(TURN_ORDER, key=lambda d: (ray_risk[d], d is self._direction))
        if ray_risk[best] < self._shoot_threshold:
            return None

        if best is self._direction:
            self._explanation = f"Wumpus na linha de tiro com {ray_risk[best]:.0%}: atirar"
            return Action.SHOOT
        if self._aim_turns_left == 0:
            return None
        self._aim_turns_left -= 1
        self._explanation = f"Wumpus a {ray_risk[best]:.0%} na direção {best.value}: mirar"
        return _turn_toward(self._direction, best)

    def _candidates(self) -> list[Position]:
        kb = self._require_kb()
        visited = set(kb.pit_evidence)
        found: set[Position] = set()
        for cell in visited:
            for dx, dy in DELTA.values():
                neighbor = Position(cell.x + dx, cell.y + dy)
                if (
                    0 <= neighbor.x < self._size
                    and 0 <= neighbor.y < self._size
                    and neighbor not in visited
                ):
                    found.add(neighbor)
        return sorted(found, key=_row_major)

    def _choose_target(self) -> tuple[Position, list[Action], float] | None:
        candidates = self._candidates()
        acceptable = {c for c in candidates if self.cell_risk(c) <= self._risk_threshold}
        if not acceptable:
            self._target = None
            return None

        routes = self._search(acceptable)
        if self._target not in acceptable or self._target not in routes:
            options = [
                (routes[c][0] + DEATH_PENALTY_WEIGHT * self.cell_risk(c), _row_major(c), c)
                for c in acceptable
                if c in routes
            ]
            if not options:
                self._target = None
                return None
            self._target = min(options)[2]

        cost, actions = routes[self._target]
        return self._target, actions, cost + DEATH_PENALTY_WEIGHT * self.cell_risk(self._target)

    def _search(self, goals: set[Position]) -> dict[Position, tuple[int, list[Action]]]:
        """Menor número de ações (com giros) até cada meta, andando só por células visitadas.

        Uma meta desconhecida só pode ser o último passo. Devolve, para cada meta
        alcançável, o custo em ações e a sequência de ações.
        """
        kb = self._require_kb()
        known = set(kb.pit_evidence)
        start: _State = (self._position, self._direction)
        best: dict[_State, int] = {start: 0}
        came_from: dict[_State, tuple[_State, Action]] = {}
        queue: list[tuple[int, int, _State]] = [(0, 0, start)]
        order = {d: i for i, d in enumerate(TURN_ORDER)}
        counter = 1
        arrival: dict[Position, tuple[int, _State]] = {}

        while queue:
            cost, _, state = heapq.heappop(queue)
            if cost > best.get(state, cost):
                continue
            position, direction = state
            if position in goals and position not in arrival:
                arrival[position] = (cost, state)
            if position not in known and position != self._position:
                continue  # meta desconhecida: não se expande

            moves: list[tuple[Action, _State]] = [
                (Action.TURN_LEFT, (position, TURN_ORDER[(order[direction] - 1) % 4])),
                (Action.TURN_RIGHT, (position, TURN_ORDER[(order[direction] + 1) % 4])),
            ]
            dx, dy = DELTA[direction]
            ahead = Position(position.x + dx, position.y + dy)
            if 0 <= ahead.x < self._size and 0 <= ahead.y < self._size:
                if ahead in known or ahead in goals:
                    moves.append((Action.FORWARD, (ahead, direction)))

            for action, nxt in moves:
                if cost + 1 < best.get(nxt, cost + 2):
                    best[nxt] = cost + 1
                    came_from[nxt] = (state, action)
                    heapq.heappush(queue, (cost + 1, counter, nxt))
                    counter += 1

        routes: dict[Position, tuple[int, list[Action]]] = {}
        for goal, (cost, state) in arrival.items():
            actions: list[Action] = []
            while state in came_from:
                state, action = came_from[state]
                actions.append(action)
            actions.reverse()
            if actions or goal == self._position:
                routes[goal] = (cost, actions)
        return routes

    # ---- dead reckoning ----

    def _apply(self, action: Action) -> None:
        if action is Action.TURN_LEFT:
            self._direction = TURN_ORDER[(TURN_ORDER.index(self._direction) - 1) % 4]
        elif action is Action.TURN_RIGHT:
            self._direction = TURN_ORDER[(TURN_ORDER.index(self._direction) + 1) % 4]
        elif action is Action.FORWARD:
            dx, dy = DELTA[self._direction]
            target = Position(self._position.x + dx, self._position.y + dy)
            if 0 <= target.x < self._size and 0 <= target.y < self._size:
                self._position = target
        elif action is Action.GRAB:
            self._has_gold = True
        elif action is Action.SHOOT:
            self._has_arrow = False

