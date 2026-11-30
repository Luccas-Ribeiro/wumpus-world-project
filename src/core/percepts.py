"""Cálculo das percepções locais

Regras:
- BREEZE: há poço em uma célula vizinha (cima, baixo, esquerda, direita).
- STENCH: o Wumpus está vivo em uma célula vizinha.
- GLITTER: o ouro está na própria célula.
- SCREAM: a flecha matou o Wumpus neste passo.
"""

from src.core.generator import WorldLayout
from src.core.models import Percept, Position


def neighbors(position: Position, size: int) -> list[Position]:
    """Células adjacentes dentro da grade, sem diagonais."""
    candidates = [
        Position(position.x + 1, position.y),
        Position(position.x - 1, position.y),
        Position(position.x, position.y + 1),
        Position(position.x, position.y - 1),
    ]
    return [p for p in candidates if 0 <= p.x < size and 0 <= p.y < size]


def percepts_at(
    layout: WorldLayout,
    position: Position,
    wumpus_pos: Position | None,
    screamed: bool = False,
) -> list[Percept]:
    """Percepções recebidas pelo agente na célula `position`"""

    adjacent = neighbors(position, layout.size)
    percepts: list[Percept] = []

    if any(p in layout.pits for p in adjacent):
        percepts.append(Percept.BREEZE)

    if wumpus_pos is not None and wumpus_pos in adjacent:
        percepts.append(Percept.STENCH)

    if position == layout.gold:
        percepts.append(Percept.GLITTER)

    if screamed:
        percepts.append(Percept.SCREAM)

    return percepts
