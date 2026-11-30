"""Teste obrigatório da reprodutibilidade por seed (tarefa 1.10).

Garante que a mesma seed gera o mesmo mundo e a mesma sequência de
movimentos do Wumpus. Sem isso, os benchmarks não são comparáveis.
"""

import pytest

from src.core.config import WorldConfig
from src.core.environment import WumpusEnvironment
from src.core.generator import START, generate_layout
from src.core.models import Action
from src.core.percepts import neighbors

SEEDS = [0, 1, 4, 7, 42, 123, 999]
SIZES = [4, 10, 15]


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("seed", SEEDS)
def test_mesma_seed_gera_mesmo_mundo(size, seed):
    config = WorldConfig(size=size, seed=seed)

    assert generate_layout(config) == generate_layout(config)


@pytest.mark.parametrize("seed", SEEDS)
def test_mesma_seed_gera_mesma_sequencia_do_wumpus(seed):
    config = WorldConfig(size=6, seed=seed, wumpus_move_every=1)

    def trajetoria_do_wumpus() -> list:
        env = WumpusEnvironment()
        env.reset(config)
        posicoes = [env._wumpus_pos]
        # Ações neutras: só gira, para o agente não morrer nem sair.
        for _ in range(30):
            if env.is_over():
                break
            env.step(Action.TURN_RIGHT)
            posicoes.append(env._wumpus_pos)
        return posicoes

    assert trajetoria_do_wumpus() == trajetoria_do_wumpus()


@pytest.mark.parametrize(("seed", "pit_count"), [(4, None), (11, 13)])
def test_ouro_pode_ser_alcancado_sem_cruzar_pocos(seed, pit_count):
    config = WorldConfig(size=4, seed=seed, pit_count=pit_count)
    layout = generate_layout(config)

    reachable = {START}
    frontier = {START}
    while frontier:
        frontier = {
            neighbor
            for position in frontier
            for neighbor in neighbors(position, layout.size)
            if neighbor not in layout.pits and neighbor not in reachable
        }
        reachable.update(frontier)

    assert layout.gold in reachable
    assert len(layout.pits) == config.resolved_pit_count()
    special_positions = {START, layout.gold, layout.wumpus}
    assert len(special_positions) == 3
    assert layout.pits.isdisjoint(special_positions)


def test_config_rejeita_pocos_que_deixariam_uma_celula_para_ouro_e_wumpus():
    with pytest.raises(ValueError, match="pit_count"):
        WorldConfig(size=4, seed=0, pit_count=14)
