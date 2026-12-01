"""Agente aleatório baseline (implementa o contrato Agent sem acessar o ambiente)."""

import random

from src.agents.agent_base import Agent
from src.core.models import Action, Percept


class RandomAgent(Agent):
    """Escolhe ações aleatórias de forma reprodutível a partir de uma seed própria."""

    name = "Agente Aleatório"

    def __init__(self, seed: int | None = None) -> None:
        self._seed = seed
        self._rng = random.Random(seed)
        self._size = 0
        self._has_gold = False
        self._has_arrow = True

    def reset(self, size: int) -> None:
        self._size = size
        self._rng = random.Random(self._seed)
        self._has_gold = False
        self._has_arrow = True

    def act(self, percepts: list[Percept]) -> Action:
        if Percept.GLITTER in percepts and not self._has_gold:
            self._has_gold = True
            return Action.GRAB

        actions: list[Action] = [
            Action.FORWARD,
            Action.TURN_LEFT,
            Action.TURN_RIGHT,
        ]
        weights: list[float] = [0.55, 0.2, 0.2]

        if self._has_arrow:
            actions.append(Action.SHOOT)
            weights.append(0.05)

        if self._has_gold:
            actions.append(Action.CLIMB)
            weights.append(0.2)

        choice = self._rng.choices(actions, weights=weights, k=1)[0]
        if choice is Action.SHOOT:
            self._has_arrow = False
        return choice
