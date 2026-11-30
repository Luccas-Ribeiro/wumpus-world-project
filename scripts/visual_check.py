"""Verificação visual da reprodutibilidade por seed.

Desenha o mundo em ASCII e a trajetória do Wumpus turno a turno, para duas
execuções com a mesma seed, lado a lado. Se as duas colunas forem iguais,
a reprodutibilidade está funcionando.

Uso (na raiz do projeto):
    python -m scripts.visual_check
    python -m scripts.visual_check --size 8 --seed 42 --turns 6
"""


import argparse

from src.core.config import WorldConfig
from src.core.environment import WumpusEnvironment
from src.core.generator import START, WorldLayout
from src.core.models import Action, Position

GAP = "    "


def render(size: int, layout: WorldLayout, wumpus: Position | None, agent: Position) -> list[str]:
    """Linhas de texto do mapa. y cresce para cima, como no README."""
    lines = []
    for y in reversed(range(size)):
        row = []
        for x in range(size):
            p = Position(x, y)
            if wumpus is not None and p == wumpus:
                symbol = "W"
            elif p == agent:
                symbol = "A"
            elif p == layout.gold:
                symbol = "G"
            elif p in layout.pits:
                symbol = "P"
            elif p == START:
                symbol = "S"
            else:
                symbol = "."
            row.append(symbol)
        lines.append(" ".join(row))
    return lines


def side_by_side(blocks: list[list[str]], titles: list[str]) -> str:
    width = max(len(line) for block in blocks for line in block)
    height = max(len(block) for block in blocks)
    out = [GAP.join(t.ljust(width) for t in titles)]
    for i in range(height):
        cells = []
        for block in blocks:
            line = block[i] if i < len(block) else ""
            cells.append(line.ljust(width))
        out.append(GAP.join(cells))
    return "\n".join(out)


def trajectory(config: WorldConfig, turns: int):
    """Roda turnos neutros (só gira). Devolve o layout, a posição do Wumpus a
    cada turno e o resultado do episódio."""
    env = WumpusEnvironment()
    env.reset(config)
    positions = [env._wumpus_pos]
    for _ in range(turns):
        if env.is_over():
            break
        env.step(Action.TURN_RIGHT)
        positions.append(env._wumpus_pos)
    return env._world, positions, env.outcome()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--size", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--turns", type=int, default=4)
    args = parser.parse_args()

    config = WorldConfig(size=args.size, seed=args.seed, wumpus_move_every=1)

    print("Legenda: A agente | W Wumpus | G ouro | P poço | S início | . vazio\n")

    layout_a, traj_a, outcome_a = trajectory(config, args.turns)
    _, traj_b, outcome_b = trajectory(config, args.turns)

    # Primeiro, o mundo inicial e a comparação das duas execuções
    print("Mapa inicial (duas execuções com a mesma seed):")
    base = render(args.size, layout_a, traj_a[0], START)
    print(side_by_side([base, base], ["execução 1", "execução 2"]))
    print()

    # Depois, a trajetória do Wumpus turno a turno
    print("Trajetória do Wumpus (execução 1 | execução 2):")
    frames_1 = [render(args.size, layout_a, p, START) for p in traj_a]
    frames_2 = [render(args.size, layout_a, p, START) for p in traj_b]
    titles = [f"turno {i}" for i in range(len(traj_a))]

    for i in range(len(traj_a)):
        print(side_by_side([frames_1[i], frames_2[i]], [f"{titles[i]} (1)", f"{titles[i]} (2)"]))
        print()

    print("Trajetórias iguais:", traj_a == traj_b)
    print("Resultado (execução 1):", outcome_a.value if outcome_a else "episódio ainda em andamento")
    print("Resultado (execução 2):", outcome_b.value if outcome_b else "episódio ainda em andamento")


if __name__ == "__main__":
    main()
