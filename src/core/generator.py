"""Geração do layout do mundo a partir da seed."""

import random
from dataclasses import dataclass

from src.core.config import WorldConfig
from src.core.models import Position

START = Position(0, 0)


@dataclass(frozen=True)
class WorldLayout:

    size: int
    pits: frozenset[Position]
    wumpus: Position
    gold: Position


def generate_layout(config: WorldConfig) -> WorldLayout:
    """Gera poços, Wumpus e ouro a partir de config.seed"""
    rng = random.Random(config.seed)

    candidates = [
        Position(x, y)
        for y in range(config.seed)
        for x in range(config.seed)
        if Position(x, y) != START
    ]

    pits = frozenset(rng.sample(candidates, config.resolved_pit_count()))

    free = [c for c in candidates if c not in pits]
    wumpus = rng.choice(free)
    free.remove(wumpus)
    gold = rng.choice(free)

    return WorldLayout(size=config.size, pits=pits, wumpus=wumpus, gold=gold)
