import random

import pytest
from sympy import And, Equivalent, Implies, Not, Or, S, Symbol, symbols

from src.core.config import WorldConfig
from src.core.generator import START, generate_layout
from src.core.models import Percept, Position, neighbors
from src.core.percepts import percepts_at
from src.inference.logical import (
    LOGICAL_ENGINES,
    DPLLEngine,
    ForwardChainingEngine,
    ResolutionEngine,
    create_logical_engine,
)
from src.inference.logical.cnf import to_cnf
from src.inference.logical.forward_chaining import to_horn
from src.inference.logical.common import symbol_id
from src.kb.logical_kb import LogicalKB, symbol_at

A, B, C, D = symbols("A B C D")
COMPLETE_ENGINES = (DPLLEngine, ResolutionEngine)
ALL_ENGINES = (DPLLEngine, ResolutionEngine, ForwardChainingEngine)


class SentenceKB:
    """KB fake só com sentences, pra testar os motores sem a LogicalKB."""

    def __init__(self, *sentences):
        self.sentences = sentences


def clauses(*items):
    return {frozenset(item) for item in items}


def test_cnf_elimina_equivalencia_e_aplica_de_morgan():
    assert set(to_cnf(Equivalent(A, Or(B, C)))) == clauses(
        {("A", False), ("B", True), ("C", True)},
        {("A", True), ("B", False)},
        {("A", True), ("C", False)},
    )
    assert set(to_cnf(Implies(A, B))) == clauses({("A", False), ("B", True)})
    assert set(to_cnf(Not(And(A, Not(B))))) == clauses({("A", False), ("B", True)})


def test_cnf_distribui_ou_sobre_e_e_descarta_tautologias():
    assert set(to_cnf(Or(And(A, B), And(C, D)))) == clauses(
        {("A", True), ("C", True)},
        {("A", True), ("D", True)},
        {("B", True), ("C", True)},
        {("B", True), ("D", True)},
    )
    assert set(to_cnf(Or(And(A, B), Not(A)))) == clauses({("A", False), ("B", True)})


def test_traducao_horn_gera_uma_regra_por_literal():
    a, b, c = symbol_id("A"), symbol_id("B"), symbol_id("C")
    rules = {(frozenset(rule.premises), rule.conclusion) for rule in to_horn(frozenset({-a, b, c}))}
    assert rules == {
        (frozenset({-b, -c}), -a),
        (frozenset({a, -c}), b),
        (frozenset({a, -b}), c),
    }


@pytest.mark.parametrize("engine_class", ALL_ENGINES)
def test_motores_provam_modus_ponens_e_recusam_o_que_nao_segue(engine_class):
    engine = engine_class()
    kb = SentenceKB(A, Implies(A, B), Implies(And(B, C), D))

    assert engine.entails(kb, B)
    assert engine.entails(kb, And(A, B))
    assert not engine.entails(kb, D)
    assert not engine.entails(kb, Not(B))


@pytest.mark.parametrize("engine_class", COMPLETE_ENGINES)
def test_motores_completos_raciocinam_por_casos(engine_class):
    kb = SentenceKB(Or(A, B), Or(A, Not(B)))
    assert engine_class().entails(kb, A)


def test_encadeamento_e_incompleto_sem_raciocinio_por_casos():
    kb = SentenceKB(Or(A, B), Or(A, Not(B)))
    assert not ForwardChainingEngine().entails(kb, A)
    assert ForwardChainingEngine.complete is False


def test_dpll_detecta_satisfazibilidade():
    a, b = symbol_id("A"), symbol_id("B")
    engine = DPLLEngine()
    assert engine.satisfiable([frozenset({a, b}), frozenset({-a})])
    assert not engine.satisfiable([frozenset({a, b}), frozenset({-a}), frozenset({-b})])
    assert not engine.satisfiable([frozenset()])
    assert engine.satisfiable([])


@pytest.mark.parametrize("engine_class", COMPLETE_ENGINES)
def test_motores_completos_lidam_com_kb_inconsistente_e_consulta_falsa(engine_class):
    engine = engine_class()
    assert engine.entails(SentenceKB(S.false), A)
    assert engine.entails(SentenceKB(A, Not(A)), B)
    assert engine.entails(SentenceKB(A, Not(A)), S.false)
    assert not engine.entails(SentenceKB(A), S.false)


def aima_kb(engine):
    # exemplo do livro: [1,1], [2,1] e [1,2] do AIMA são (0,0), (1,0) e (0,1) aqui
    kb = LogicalKB(engine, width=4)
    kb.tell(START, [])
    kb.tell(Position(1, 0), [Percept.BREEZE])
    kb.tell(Position(0, 1), [Percept.STENCH])
    return kb


@pytest.mark.parametrize("engine_class", ALL_ENGINES)
def test_exemplo_aima_no_mundo_4x4(engine_class):
    kb = aima_kb(engine_class())

    assert kb.ask(Position(1, 1))  # [2,2] é segura
    assert kb.ask_wumpus(Position(0, 2))  # Wumpus em [1,3]
    assert kb.ask_sentence(symbol_at("P", Position(2, 0)))  # poço em [3,1]
    assert not kb.ask(Position(2, 0))
    assert not kb.ask(Position(0, 2))
    assert not kb.ask(Position(3, 3))  # longe demais, não dá pra saber


def stench_by_cases_kb(engine):
    """Fedor em (0,2) e em (1,1). Como só tem um Wumpus, ele tem que estar em (1,2)."""
    kb = LogicalKB(engine, width=4)
    kb.tell(START, [])
    kb.tell(Position(0, 1), [])
    kb.tell(Position(1, 0), [])
    kb.tell(Position(1, 1), [Percept.STENCH])
    kb.tell(Position(0, 2), [Percept.BREEZE, Percept.STENCH])
    return kb


def test_onde_o_encadeamento_e_incompleto_no_wumpus():
    # sobra W_2_1 ∨ W_1_2 e W_1_2 ∨ W_0_3. Pra concluir W_1_2 tem que raciocinar por casos,
    # o que o encadeamento não faz
    for engine_class in COMPLETE_ENGINES:
        kb = stench_by_cases_kb(engine_class())
        assert kb.ask(Position(2, 1))
        assert kb.ask_wumpus(Position(1, 2))

    kb = stench_by_cases_kb(ForwardChainingEngine())
    assert not kb.ask(Position(2, 1))
    assert not kb.ask_wumpus(Position(1, 2))


def explored_kbs(size, seed, steps):
    """Anda pelo mundo só por células seguras (olhando o gabarito) e monta uma KB por motor."""
    layout = generate_layout(WorldConfig(size=size, seed=seed))
    kbs = {engine_class: LogicalKB(engine_class(), size) for engine_class in ALL_ENGINES}
    rng = random.Random(seed)
    visited = [START]
    for _ in range(steps):
        position = rng.choice(visited)
        safe = [n for n in neighbors(position, size) if n not in layout.pits and n != layout.wumpus]
        if safe:
            position = rng.choice(safe)
        if position not in visited:
            visited.append(position)
        for kb in kbs.values():
            kb.tell(position, percepts_at(layout, position, layout.wumpus))
    frontier = {n for v in visited for n in neighbors(v, size)} - set(visited)
    return layout, kbs, sorted(frontier, key=lambda p: (p.x, p.y))


@pytest.mark.parametrize(("size", "seed"), [(4, s) for s in range(12)] + [(6, 1), (6, 2)])
def test_dpll_e_resolucao_dao_as_mesmas_respostas(size, seed):
    layout, kbs, frontier = explored_kbs(size, seed, steps=3 * size)
    for cell in frontier:
        proved = kbs[DPLLEngine].ask(cell)
        assert kbs[ResolutionEngine].ask(cell) == proved
        assert kbs[DPLLEngine].ask_wumpus(cell) == kbs[ResolutionEngine].ask_wumpus(cell)
        if proved:  # se provou que é segura, tem que ser segura de verdade
            assert cell not in layout.pits and cell != layout.wumpus
        if kbs[ForwardChainingEngine].ask(cell):  # o encadeamento nunca pode provar mais que o DPLL
            assert proved


@pytest.mark.parametrize("engine_class", ALL_ENGINES)
def test_movimento_do_wumpus_invalida_provas_antigas(engine_class):
    kb = LogicalKB(engine_class(), width=4)
    kb.tell(START, [])
    assert kb.ask(Position(1, 0))  # sem brisa e sem fedor, então o vizinho é seguro

    kb.tell(Position(1, 0), [Percept.WUMPUS_MOVED])
    assert not kb.ask(Position(0, 1))  # o Wumpus pode ter vindo pra cá
    assert kb.ask_sentence(Not(symbol_at("P", Position(0, 1))))  # mas o que sabemos dos poços continua valendo


@pytest.mark.parametrize("engine_class", ALL_ENGINES)
def test_grito_torna_todas_as_celulas_livres_de_wumpus(engine_class):
    kb = LogicalKB(engine_class(), width=4)
    kb.tell(START, [Percept.STENCH])
    kb.tell(START, [Percept.SCREAM])
    assert all(
        kb.ask_sentence(Not(symbol_at("W", Position(x, y)))) for x in range(4) for y in range(4)
    )


def test_registro_de_motores():
    assert list(LOGICAL_ENGINES) == ["dpll", "resolution", "forward_chaining"]
    for engine_id, engine_class in LOGICAL_ENGINES.items():
        engine = create_logical_engine(engine_id)
        assert isinstance(engine, engine_class)
        assert engine.name == engine_class.name
    with pytest.raises(ValueError):
        create_logical_engine("Oráculo")


@pytest.mark.parametrize("engine_class", ALL_ENGINES)
def test_instrumentacao_conta_consultas_inferencias_e_tempo(engine_class):
    engine = engine_class()
    kb = aima_kb(engine)
    kb.ask(Position(1, 1))
    kb.ask(Position(2, 0))

    assert engine.stats.queries == 2
    assert engine.stats.inferences > 0
    assert engine.stats.last_inferences > 0
    assert engine.stats.seconds >= engine.stats.last_seconds > 0
    engine.reset_stats()
    assert engine.stats.queries == 0


def test_resolucao_desiste_ao_atingir_o_limite_de_clausulas():
    # X0 ⇒ X1, ..., X9 ⇒ X10. Provar X0 ⇒ X10 precisa de umas dez resoluções
    kb = SentenceKB(*(Implies(Symbol(f"X{i}"), Symbol(f"X{i + 1}")) for i in range(10)))
    query = Implies(Symbol("X0"), Symbol("X10"))
    assert ResolutionEngine().entails(kb, query)

    engine = ResolutionEngine(max_clauses=3)
    assert not engine.entails(kb, query)  # False aqui quer dizer que não conseguiu provar
    assert engine.stats.limit_hits == 1


def test_resolucao_respeita_limite_de_tempo_mesmo_sem_gerar_clausulas_novas():
    # Muitos pares que geram tautologias ou duplicatas (ex.: A ∨ B ∨ ¬C com ¬A ∨ ¬B ∨ C)
    vars_ = [Symbol(f"V{i}") for i in range(25)]
    sentences = [Or(A, v, Not(B)) for v in vars_] + [Or(Not(A), Not(v), B) for v in vars_]
    kb = SentenceKB(*sentences)
    engine = ResolutionEngine(max_clauses=100_000, max_seconds=0.0)
    assert not engine.entails(kb, Not(A))
    assert engine.stats.limit_hits == 1


@pytest.mark.parametrize("engine_class", ALL_ENGINES)
def test_cache_invalida_apos_tell_e_reset(engine_class):
    engine = engine_class()
    kb = LogicalKB(engine, width=4)
    v0 = kb.version
    assert not kb.ask(Position(1, 0))

    kb.tell(START, [])
    assert kb.version > v0
    assert kb.ask(Position(1, 0))

    v1 = kb.version
    kb.reset()
    assert kb.version > v1
    assert not kb.ask(Position(1, 0))


def test_can_prove_wumpus_sem_e_com_fedor_e_por_eliminacao():
    kb = LogicalKB(DPLLEngine(), width=2)
    kb.tell(START, [])
    # Em grade 2x2 sem fedor em (0, 0), sobra apenas (1, 1) como candidata:
    # mesmo sem fedor ativo, o Wumpus pode ser provado por eliminação!
    assert kb.can_prove_wumpus() is True
    assert kb.ask_wumpus(Position(1, 1)) is True

    kb4 = LogicalKB(DPLLEngine(), width=4)
    kb4.tell(START, [])
    assert kb4.can_prove_wumpus() is False

    kb4.tell(Position(1, 0), [Percept.STENCH])
    assert kb4.can_prove_wumpus() is True

    kb4.tell(Position(1, 0), [Percept.SCREAM])
    assert kb4.can_prove_wumpus() is False
