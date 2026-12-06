"""Testes dos motores de inferência probabilística (Fase 6)."""

import random
from itertools import product

import pytest

from src.core.config import WorldConfig
from src.core.generator import START, generate_layout
from src.core.models import Percept, Position, neighbors
from src.core.percepts import percepts_at
from src.inference.probabilistic import (
    PROBABILISTIC_ENGINES,
    EnumerationEngine,
    VariableEliminationEngine,
    create_probabilistic_engine,
)
from src.inference.probabilistic.variable_elimination import Factor
from src.kb.probabilistic_kb import ProbabilisticKB

ENGINES = [EnumerationEngine, VariableEliminationEngine]


def make_kb(engine_class, size=4, prior=0.2) -> ProbabilisticKB:
    return ProbabilisticKB(engine_class(), size, pit_prior=prior)


def aima_kb(engine_class) -> ProbabilisticKB:
    """Exemplo do AIMA: início sem brisa e brisa nas duas células vizinhas à origem."""
    kb = make_kb(engine_class)
    kb.tell(START, [])
    kb.tell(Position(1, 0), [Percept.BREEZE])
    kb.tell(Position(0, 1), [Percept.BREEZE])
    return kb


@pytest.mark.parametrize("engine_class", ENGINES)
def test_exemplo_do_aima(engine_class):
    kb = aima_kb(engine_class)

    assert kb.ask(Position(0, 2)) == pytest.approx(0.31, abs=0.005)  # [1,3] no AIMA
    assert kb.ask(Position(2, 0)) == pytest.approx(0.31, abs=0.005)  # [3,1] no AIMA
    assert kb.ask(Position(1, 1)) == pytest.approx(0.86, abs=0.005)  # [2,2] no AIMA


def test_exemplo_do_aima_tem_valores_exatos():
    # Pesos: com poço em (1,1): 0,2. Sem ele, os dois vizinhos precisam de poço: 0,8·0,2·0,2.
    total = 0.2 + 0.8 * 0.2 * 0.2
    kb = aima_kb(VariableEliminationEngine)

    assert kb.ask(Position(1, 1)) == pytest.approx(0.2 / total)
    assert kb.ask(Position(0, 2)) == pytest.approx((0.2 * 0.2 + 0.8 * 0.2 * 0.2) / total)


def test_enumeracao_e_eliminacao_coincidem_no_exemplo_do_aima():
    enumeration = aima_kb(EnumerationEngine).pit_probabilities()
    elimination = aima_kb(VariableEliminationEngine).pit_probabilities()

    assert enumeration.keys() == elimination.keys()
    for position, probability in enumeration.items():
        assert elimination[position] == pytest.approx(probability, abs=1e-12)


@pytest.mark.parametrize("engine_class", ENGINES)
def test_celulas_conhecidas_e_independentes_da_evidencia(engine_class):
    kb = aima_kb(engine_class)

    assert kb.ask(START) == 0.0
    assert kb.ask(Position(1, 0)) == 0.0  # visitada
    assert kb.ask(Position(3, 3)) == pytest.approx(0.2)  # longe da evidência: só o prior


@pytest.mark.parametrize("engine_class", ENGINES)
def test_sem_brisa_nos_vizinhos_nao_ha_poco(engine_class):
    kb = make_kb(engine_class)
    kb.tell(START, [])

    assert kb.ask(Position(1, 0)) == 0.0
    assert kb.ask(Position(0, 1)) == 0.0
    assert kb.ask(Position(1, 1)) == pytest.approx(0.2)


@pytest.mark.parametrize("engine_class", ENGINES)
def test_brisa_com_um_unico_vizinho_possivel_prova_o_poco(engine_class):
    kb = make_kb(engine_class)
    kb.tell(START, [Percept.BREEZE])
    kb.tell(Position(1, 0), [])  # sem brisa: (2,0) e (1,1) sem poço

    assert kb.ask(Position(0, 1)) == pytest.approx(1.0)


@pytest.mark.parametrize("engine_class", ENGINES)
def test_prior_diferente_muda_a_resposta(engine_class):
    kb = make_kb(engine_class, prior=0.5)
    kb.tell(START, [Percept.BREEZE])

    # P(poço em um dos dois vizinhos | brisa) = 0,5 / (1 - 0,25)
    assert kb.ask(Position(1, 0)) == pytest.approx(0.5 / 0.75)


@pytest.mark.parametrize("engine_class", ENGINES)
def test_evidencia_inconsistente_levanta_erro(engine_class):
    kb = make_kb(engine_class, size=4)
    kb.tell(START, [Percept.BREEZE])
    kb.tell(Position(1, 0), [])
    kb.tell(Position(0, 1), [])  # a brisa da origem não tem mais onde se explicar

    with pytest.raises(ValueError, match="inconsistentes"):
        kb.ask(Position(1, 1))


def _brute_force(kb: ProbabilisticKB, size: int, prior: float) -> dict[Position, float]:
    """Soma sobre todos os mundos de poços possíveis, sem nenhuma otimização."""
    cells = [Position(x, y) for y in range(size) for x in range(size)]
    unknown = [c for c in cells if c not in kb.pit_evidence]
    mass = dict.fromkeys(cells, 0.0)
    total = 0.0
    for values in product((False, True), repeat=len(unknown)):
        pits = dict(kb.pit_evidence)
        pits.update(zip(unknown, values))
        if any(
            any(pits[n] for n in neighbors(c, size)) != felt for c, felt in kb.breezes.items()
        ):
            continue
        weight = 1.0
        for cell, has_pit in zip(unknown, values):
            weight *= prior if has_pit else 1.0 - prior
        total += weight
        for cell, has_pit in zip(unknown, values):
            if has_pit:
                mass[cell] += weight
    return {c: mass[c] / total for c in cells}


def _observe_random_walk(engine_class, seed: int, size: int = 4, prior: float = 0.2):
    """Visita células seguras de um mundo gerado e registra só as brisas."""
    layout = generate_layout(WorldConfig(size=size, seed=seed, pit_count=3))
    rng = random.Random(seed)
    kb = ProbabilisticKB(engine_class(), size, pit_prior=prior)
    visited = [START]
    kb.tell(START, [p for p in percepts_at(layout, START, None) if p is Percept.BREEZE])
    for _ in range(rng.randint(1, 6)):
        options = [
            n
            for cell in visited
            for n in neighbors(cell, size)
            if n not in visited and n not in layout.pits
        ]
        if not options:
            break
        cell = rng.choice(sorted(options, key=lambda p: (p.y, p.x)))
        visited.append(cell)
        kb.tell(cell, [p for p in percepts_at(layout, cell, None) if p is Percept.BREEZE])
    return kb


@pytest.mark.parametrize("seed", range(12))
def test_motores_coincidem_com_forca_bruta_em_mundos_gerados(seed):
    expected = _brute_force(_observe_random_walk(EnumerationEngine, seed), 4, 0.2)

    for engine_class in ENGINES:
        answers = _observe_random_walk(engine_class, seed).pit_probabilities()
        for position, probability in expected.items():
            assert answers[position] == pytest.approx(probability, abs=1e-9), (
                engine_class.__name__,
                seed,
                position,
            )


def test_eliminacao_aguenta_grade_grande_com_fronteira_longa():
    size = 12
    kb = make_kb(VariableEliminationEngine, size=size, prior=0.15)
    for x in range(size):  # percorre a primeira linha sentindo brisa em todas
        kb.tell(Position(x, 0), [Percept.BREEZE] if x else [])

    answers = kb.pit_probabilities()

    assert all(0.0 <= p <= 1.0 for p in answers.values())
    assert answers[Position(size - 1, 1)] > 0.15  # a brisa na ponta sobe o risco


def test_fator_restricao_produto_e_soma():
    a, b = Position(1, 0), Position(0, 1)
    f = Factor((a,), {(False,): 0.8, (True,): 0.2})
    g = Factor((a, b), {(False, False): 1.0, (False, True): 0.0, (True, False): 0.5, (True, True): 0.5})

    product_ab = f.multiply(g)
    assert product_ab.variables == (a, b)
    assert product_ab.table[(True, True)] == pytest.approx(0.1)
    assert product_ab.table[(False, True)] == 0.0

    restricted = g.restrict(a, True)
    assert restricted.variables == (b,)
    assert restricted.table == {(False,): 0.5, (True,): 0.5}

    summed = product_ab.sum_out(b)
    assert summed.variables == (a,)
    assert summed.table[(False,)] == pytest.approx(0.8)
    assert summed.table[(True,)] == pytest.approx(0.2)
    assert summed.normalize().table[(True,)] == pytest.approx(0.2)


def test_registro_de_motores():
    assert set(PROBABILISTIC_ENGINES) == {"enumeration", "variable_elimination"}
    for engine_id, engine_class in PROBABILISTIC_ENGINES.items():
        engine = create_probabilistic_engine(engine_id)
        assert isinstance(engine, engine_class)
        assert engine.name
    with pytest.raises(ValueError, match="desconhecido"):
        create_probabilistic_engine("inexistente")


@pytest.mark.parametrize("engine_class", ENGINES)
def test_instrumentacao_conta_consultas_inferencias_e_tempo(engine_class):
    kb = aima_kb(engine_class)
    engine = kb._engine
    kb.ask(Position(1, 1))
    kb.ask(Position(2, 0))

    assert engine.stats.queries == 2
    assert engine.stats.inferences > 0
    assert engine.stats.last_inferences > 0
    assert engine.stats.seconds >= engine.stats.last_seconds > 0

    kb.pit_probabilities()
    assert engine.stats.queries == 3
    assert engine.stats.last_inferences > 0

    engine.reset_stats()
    assert engine.stats.queries == 0
    assert engine.stats.inferences == 0
    assert engine.stats.seconds == 0.0


# ---- Wumpus móvel (6.6) ----


@pytest.mark.parametrize("engine_class", ENGINES)
def test_movimento_do_wumpus_descarta_so_a_evidencia_do_wumpus(engine_class):
    kb = make_kb(engine_class)
    kb.tell(START, [Percept.BREEZE, Percept.STENCH])
    stench = kb.wumpus_probabilities()
    assert stench[Position(1, 0)] == pytest.approx(0.5)
    assert stench[Position(0, 1)] == pytest.approx(0.5)
    assert stench[Position(1, 1)] == 0.0

    kb.tell(Position(1, 0), [Percept.WUMPUS_MOVED, Percept.STENCH])

    # A brisa da origem (poços, estáticos) continua valendo: só (0,1) pode ter o poço.
    assert kb.ask(Position(0, 1)) == pytest.approx(1.0)
    # O fedor antigo foi descartado. Só vale o fedor atual em (1,0): o Wumpus está
    # em um vizinho dela, inclusive na origem, que antes era "sem Wumpus".
    moved = kb.wumpus_probabilities()
    assert moved[START] == pytest.approx(1 / 3)
    assert moved[Position(2, 0)] == pytest.approx(1 / 3)
    assert moved[Position(1, 1)] == pytest.approx(1 / 3)
    assert moved[Position(0, 1)] == 0.0  # antes 0,5, agora descartado
    assert sum(moved.values()) == pytest.approx(1.0)


@pytest.mark.parametrize("engine_class", ENGINES)
def test_grito_zera_o_risco_de_wumpus(engine_class):
    kb = make_kb(engine_class)
    kb.tell(START, [Percept.STENCH])
    kb.tell(START, [Percept.SCREAM])

    assert not kb.wumpus_alive
    assert set(kb.wumpus_probabilities().values()) == {0.0}
    assert kb.ask_wumpus(Position(1, 0)) == 0.0


def test_fedores_acumulam_entre_movimentos():
    kb = make_kb(VariableEliminationEngine)
    kb.tell(Position(1, 1), [Percept.STENCH])
    kb.tell(Position(2, 2), [])  # sem fedor: o Wumpus não está em torno de (2,2)

    risk = kb.wumpus_probabilities()
    # Vizinhos de (1,1) que não são vizinhos de (2,2): sobram (1,0) e (0,1).
    assert risk[Position(1, 0)] == pytest.approx(0.5)
    assert risk[Position(0, 1)] == pytest.approx(0.5)
    assert risk[Position(2, 1)] == 0.0
    assert risk[Position(1, 2)] == 0.0


def test_validacoes_de_posicao_do_wumpus():
    kb = make_kb(VariableEliminationEngine)
    with pytest.raises(ValueError):
        kb.ask_wumpus(Position(9, 9))
