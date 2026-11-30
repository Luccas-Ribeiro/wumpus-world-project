"""Geração do layout do mundo a partir da seed."""

import random
from collections import deque
from dataclasses import dataclass

from src.core.config import WorldConfig
from src.core.models import Position, neighbors

START = Position(0, 0)
_UNSET = object()


@dataclass(frozen=True)
class WorldLayout:

    size: int
    pits: frozenset[Position]
    wumpus: Position
    gold: Position


def has_safe_path(
    layout: WorldLayout,
    wumpus_pos: Position | None | object = _UNSET,
) -> bool:
    """Faz uma BFS do início até o ouro, evitando poços e a posição do Wumpus."""
    active_wumpus = layout.wumpus if wumpus_pos is _UNSET else wumpus_pos
    blocked = set(layout.pits)
    if isinstance(active_wumpus, Position):
        blocked.add(active_wumpus)

    if START in blocked:
        return False

    visited = {START}
    queue: deque[Position] = deque([START])
    while queue:
        position = queue.popleft()
        if position == layout.gold:
            return True

        for neighbor in neighbors(position, layout.size):
            if neighbor in blocked or neighbor in visited:
                continue
            visited.add(neighbor)
            queue.append(neighbor)

    return False


def generate_layout(config: WorldConfig) -> WorldLayout:
    """Gera um layout reprodutível a partir da seed, sem filtrar mundos."""
    rng = random.Random(config.seed)
    pit_count = config.resolved_pit_count()

    candidates = [
        Position(x, y)
        for y in range(config.size)
        for x in range(config.size)
        if Position(x, y) != START
    ]

    pits = frozenset(rng.sample(candidates, pit_count))
    free = [position for position in candidates if position not in pits]
    wumpus = rng.choice(free)
    free.remove(wumpus)
    gold = rng.choice(free)

    return WorldLayout(size=config.size, pits=pits, wumpus=wumpus, gold=gold)
