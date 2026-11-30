"""Tipos básicos do mundo

Contratos imutáveis usados pelo ambiente, pelo agente e pelo GUI.
Convenção: (0, 0) no canto inferior esquerdo do mundo, onde x = coluna e y = linha
"""

from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Position:
    """Cordenada de uma célula."""

    x: int
    y: int


def neighbors(position: Position, size: int, height: int | None = None) -> list[Position]:
    """Células adjacentes dentro da grade, sem diagonais."""
    height = size if height is None else height
    candidates = [
        Position(position.x + 1, position.y),
        Position(position.x - 1, position.y),
        Position(position.x, position.y + 1),
        Position(position.x, position.y - 1),
    ]
    return [p for p in candidates if 0 <= p.x < size and 0 <= p.y < height]


class Direction(Enum):
    """Direção para a qual o agente está virado."""

    NORTH = "N"
    EAST = "E"
    SOUTH = "S"
    WEST = "W"


class Action(Enum):
    """Ações possíveis do agente."""

    FORWARD = "forward"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"
    GRAB = "grab"
    SHOOT = "shoot"
    CLIMB = "climb"


class Percept(Enum):
    """Percepções locais recebidas pelo agente em cada passo"""

    BREEZE = "breeze"   #percepção adjacente a um poço
    STENCH = "stench"   #percepção adjacente ao Wumpus
    GLITTER = "glitter" #percepção ao haver ouro na célula pisada pelo agente
    SCREAM = "scream"   #percepção quando o Wumpus morre pela flecha
    WUMPUS_MOVED = "wumpus_moved"  # indica movimento sem revelar a posição
