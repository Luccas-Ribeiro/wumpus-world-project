"""Teste obrigatório da reprodutibilidade por seed (tarefa 1.10).

Garante que a mesma seed gera o mesmo mundo e a mesma sequência de
movimentos do Wumpus. Sem isso, os benchmarks não são comparáveis.
"""

import pytest

from src.core.config import WorldConfig
from src.core.environment import WumpusEnvironment
from src.core.generator import generate_layout
from src.core.models import Action

SEEDS = [0, 1, 7, 42, 123, 999]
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
