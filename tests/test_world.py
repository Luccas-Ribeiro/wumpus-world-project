"""Teste obrigatório da reprodutibilidade por seed (tarefa 1.10).

Garante que a mesma seed gera o mesmo mundo e a mesma sequência de
movimentos do Wumpus. Sem isso, os benchmarks não são comparáveis.
"""

import pytest

from src.core.config import WorldConfig
from src.core.environment import WumpusEnvironment
from src.core.generator import START, WorldLayout, generate_layout, has_safe_path
from src.core.models import Action, Position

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
def test_regras_de_posicionamento(seed, pit_count):
    config = WorldConfig(size=4, seed=seed, pit_count=pit_count)
    layout = generate_layout(config)

    assert len(layout.pits) == config.resolved_pit_count()
    special_positions = {START, layout.gold, layout.wumpus}
    assert len(special_positions) == 3
    assert layout.pits.isdisjoint(special_positions)


def test_has_safe_path_considera_pocos_e_wumpus():
    # Caminho livre até o ouro
    solvable = WorldLayout(
        size=4,
        pits=frozenset({Position(2, 0), Position(2, 1)}),
        wumpus=Position(3, 0),
        gold=Position(3, 3),
    )
    assert has_safe_path(solvable) is True

    # Bloqueado por poços ao redor do início
    blocked_by_pits = WorldLayout(
        size=4,
        pits=frozenset({Position(1, 0), Position(0, 1)}),
        wumpus=Position(3, 3),
        gold=Position(2, 2),
    )
    assert has_safe_path(blocked_by_pits) is False

    # Bloqueado pela posição inicial do Wumpus (poço em (1,0), Wumpus em (0,1))
    blocked_by_wumpus = WorldLayout(
        size=4,
        pits=frozenset({Position(1, 0)}),
        wumpus=Position(0, 1),
        gold=Position(2, 2),
    )
    assert has_safe_path(blocked_by_wumpus) is False
    # Se o Wumpus se move para fora do gargalo ou morre, o caminho fica seguro
    assert has_safe_path(blocked_by_wumpus, wumpus_pos=Position(3, 3)) is True
    assert has_safe_path(blocked_by_wumpus, wumpus_pos=None) is True


def test_gerador_nao_filtra_mundos_sem_caminho_seguro():
    # Com 13 poços em uma grade 4x4, quase todos os mundos não têm caminho seguro
    # e devem continuar sendo gerados normalmente sem regeneração/filtro.
    layouts = [
        generate_layout(WorldConfig(size=4, seed=seed, pit_count=13))
        for seed in range(20)
    ]
    assert any(not has_safe_path(layout) for layout in layouts)


def test_ambiente_recalcula_solvabilidade_com_posicao_atual_do_wumpus():
    env = WumpusEnvironment()
    env.reset(WorldConfig(size=4, seed=0, pit_count=0))

    # Ajusta layout controlado: (1,0) é poço e Wumpus está em (0,1) bloqueando a saída
    env._layout = WorldLayout(
        size=4,
        pits=frozenset({Position(1, 0)}),
        wumpus=Position(0, 1),
        gold=Position(2, 2),
    )
    env._wumpus_pos = Position(0, 1)
    assert env.has_safe_path() is False

    # Agente nasce virado para NORTH (0,1): atirar mata o Wumpus e libera o caminho
    env.step(Action.SHOOT)
    assert env._wumpus_pos is None
    assert env.has_safe_path() is True


def test_config_rejeita_pocos_que_deixariam_uma_celula_para_ouro_e_wumpus():
    with pytest.raises(ValueError, match="pit_count"):
        WorldConfig(size=4, seed=0, pit_count=14)
