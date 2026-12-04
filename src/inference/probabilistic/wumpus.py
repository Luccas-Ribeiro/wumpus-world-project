"""Risco de Wumpus, tratado à parte do risco de poço (6.6).

O Wumpus se move, então o fedor só descreve a posição dele **no momento da
percepção**. A `ProbabilisticKB` já descarta os fedores e as células "sem
Wumpus" sempre que ele se move (ou morre), e mantém só a evidência mais
recente. Os poços, que são estáticos, continuam com toda a evidência.

Simplificação documentada: o heatmap mostra apenas o risco de poço, que é
estável. O risco de Wumpus usa uma distribuição uniforme sobre as posições
compatíveis com a evidência recente, sem acoplar poços e Wumpus.
"""

from typing import Any

from src.core.models import Position, neighbors


def wumpus_distribution(kb: Any) -> dict[Position, float]:
    """P(Wumpus em c | evidência mais recente) para todas as células."""
    cells = [Position(x, y) for y in range(kb.height) for x in range(kb.width)]
    if not kb.wumpus_alive:
        return dict.fromkeys(cells, 0.0)

    adjacency = {
        observed: set(neighbors(observed, kb.width, kb.height)) for observed in kb.stenches
    }
    safe = kb.wumpus_safe_cells
    possible = [
        cell
        for cell in cells
        if cell not in safe
        and all((cell in adjacency[observed]) == stench for observed, stench in kb.stenches.items())
    ]
    if not possible:
        # Evidência incompatível: o mais conservador é ignorar o fedor.
        possible = [cell for cell in cells if cell not in safe]
    if not possible:
        return dict.fromkeys(cells, 0.0)

    share = 1.0 / len(possible)
    possible_set = set(possible)
    return {cell: (share if cell in possible_set else 0.0) for cell in cells}
