"""Geração do layout do mundo a partir da seed."""

import random
from dataclasses import dataclass

from src.core.config import WorldConfig
from src.core.models import Position, neighbors

START = Position(0, 0)
_LAYOUT_ATTEMPTS = 16


@dataclass(frozen=True)
class WorldLayout:

    size: int
    pits: frozenset[Position]
    wumpus: Position
    gold: Position


def _can_reach_gold(size: int, pits: frozenset[Position], gold: Position) -> bool:
    """Busca um caminho da saída ao ouro sem atravessar poços."""
    visited = {START}
    pending = [START]
    while pending:
        position = pending.pop()
        if position == gold:
            return True

        for neighbor in neighbors(position, size):
            if neighbor in pits or neighbor in visited:
                continue
            visited.add(neighbor)
            pending.append(neighbor)

    return False


def generate_layout(config: WorldConfig) -> WorldLayout:
    """Gera um layout reprodutível com um caminho sem poços até o ouro."""
    rng = random.Random(config.seed)
    pit_count = config.resolved_pit_count()

    candidates = [
        Position(x, y)
        for y in range(config.size)
        for x in range(config.size)
        if Position(x, y) != START
    ]

    for _ in range(_LAYOUT_ATTEMPTS):
        pits = frozenset(rng.sample(candidates, pit_count))
        free = [position for position in candidates if position not in pits]
        wumpus = rng.choice(free)
        free.remove(wumpus)
        gold = rng.choice(free)

        if _can_reach_gold(config.size, pits, gold):
            break
    else:
        # Em grades com muitos poços, reservar uma vizinha da saída garante um caminho.
        gold = rng.choice(neighbors(START, config.size))
        remaining = [position for position in candidates if position != gold]
        pits = frozenset(rng.sample(remaining, pit_count))
        wumpus = rng.choice([position for position in remaining if position not in pits])

    return WorldLayout(size=config.size, pits=pits, wumpus=wumpus, gold=gold)
