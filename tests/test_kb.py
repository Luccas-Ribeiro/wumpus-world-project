import pytest
from sympy import And, Equivalent, Not, Or, Symbol
from sympy.logic.boolalg import Boolean

from src.core.config import WorldConfig
from src.core.environment import WumpusEnvironment
from src.core.generator import START
from src.core.models import Action, Percept, Position
from src.inference.base import LogicalEngine, ProbabilisticEngine
from src.kb import logical_kb, probabilistic_kb


class DummyLogicalEngine(LogicalEngine):
    name = "dummy-logical"

    def __init__(self) -> None:
        self.last_query: Boolean | None = None

    def entails(self, kb, query: Boolean) -> bool:
        self.last_query = query
        sentences = set(kb.sentences)
        if isinstance(query, And):
            return all(arg in sentences for arg in query.args)
        return query in sentences


class DummyProbabilisticEngine(ProbabilisticEngine):
    name = "dummy-probabilistic"

    def probability_of_pit(self, kb, query: Position) -> float:
        if query in kb.pit_evidence:
            return float(kb.pit_evidence[query])
        return kb.network.pit_priors[query]


def test_axiomas_logicos_em_grade_retangular():
    kb = logical_kb.LogicalKB(DummyLogicalEngine(), width=3, height=2)
    pit_sentences = set(kb.pit_sentences)
    wumpus_sentences = set(kb.wumpus_sentences)
    sentences = set(kb.sentences)

    assert kb.sentences == kb.pit_sentences + kb.wumpus_sentences
    assert kb.ask(START)
    assert not kb.ask(Position(2, 1))
    assert Equivalent(Symbol("B_2_1"), Or(Symbol("P_1_1"), Symbol("P_2_0"))) in pit_sentences
    assert Equivalent(Symbol("S_2_1"), Or(Symbol("W_1_1"), Symbol("W_2_0"))) in wumpus_sentences
    assert Or(Not(Symbol("W_2_1")), Not(Symbol("W_2_0"))) in wumpus_sentences
    assert (
        Or(*(Symbol(name) for name in ("W_0_0", "W_1_0", "W_2_0", "W_0_1", "W_1_1", "W_2_1")))
        in wumpus_sentences
    )
    assert Not(Symbol("P_0_0")) in sentences
    assert Not(Symbol("W_0_0")) in sentences


def test_movimento_remove_fatos_antigos_sobre_wumpus_e_preserva_pocos():
    kb = logical_kb.LogicalKB(DummyLogicalEngine(), width=4)
    previous = Position(1, 0)
    current = Position(1, 1)
    kb.tell(previous, [Percept.BREEZE, Percept.STENCH])
    assert kb.ask(previous)
    assert Symbol("S_1_0") in kb.wumpus_sentences

    kb.tell(current, [Percept.WUMPUS_MOVED])
    pit_sentences = set(kb.pit_sentences)
    wumpus_sentences = set(kb.wumpus_sentences)
    assert Symbol("B_1_0") in pit_sentences
    assert Not(Symbol("P_1_0")) in pit_sentences
    assert Not(Symbol("W_1_0")) not in wumpus_sentences
    assert Not(Symbol("W_0_0")) not in wumpus_sentences
    assert Symbol("S_1_0") not in wumpus_sentences
    assert Not(Symbol("S_1_1")) in wumpus_sentences
    assert Not(Symbol("W_1_1")) in wumpus_sentences
    assert kb.ask(current)


def test_grito_remove_wumpus_vivo_e_reset_restaura_estado_inicial():
    kb = logical_kb.LogicalKB(DummyLogicalEngine(), width=3, height=2)
    current = Position(1, 0)
    kb.tell(current, [Percept.STENCH])
    kb.tell(current, [Percept.SCREAM])
    wumpus_sentences = set(kb.wumpus_sentences)

    assert all(
        Not(logical_kb.symbol_at("W", Position(x, y))) in wumpus_sentences
        for y in range(2)
        for x in range(3)
    )
    assert (
        Or(*(logical_kb.symbol_at("W", Position(x, y)) for y in range(2) for x in range(3)))
        not in wumpus_sentences
    )
    assert Symbol("S_1_0") not in wumpus_sentences

    kb.reset()
    assert kb.ask(START)
    assert Not(Symbol("W_2_1")) not in kb.sentences
    assert Not(Symbol("P_1_0")) not in kb.sentences


def test_consultas_de_sentenca_e_wumpus():
    engine = DummyLogicalEngine()
    kb = logical_kb.LogicalKB(engine, width=4)

    assert not kb.ask_wumpus(Position(1, 2))
    assert engine.last_query == Symbol("W_1_2")

    assert kb.ask_sentence(Not(Symbol("P_0_0")))
    assert engine.last_query == Not(Symbol("P_0_0"))
    assert not kb.ask_sentence(Symbol("B_0_0"))

    kb.tell(START, [Percept.BREEZE])
    assert kb.ask_sentence(Symbol("B_0_0"))


def test_validacoes_de_entrada_das_kbs():
    with pytest.raises(ValueError):
        logical_kb.LogicalKB(DummyLogicalEngine(), width=1, height=1)
    with pytest.raises(ValueError):
        probabilistic_kb.ProbabilisticKB(DummyProbabilisticEngine(), width=4, pit_prior=1.5)

    lkb = logical_kb.LogicalKB(DummyLogicalEngine(), width=4)
    pkb = probabilistic_kb.ProbabilisticKB(DummyProbabilisticEngine(), width=4)
    out_of_bounds = Position(4, 0)

    for fn in (
        lambda: lkb.tell(out_of_bounds, []),
        lambda: lkb.ask(out_of_bounds),
        lambda: lkb.ask_wumpus(out_of_bounds),
        lambda: pkb.ask(out_of_bounds),
    ):
        with pytest.raises(ValueError):
            fn()


def test_rede_probabilistica_e_evidencias_chegam_ao_motor():
    kb = probabilistic_kb.ProbabilisticKB(DummyProbabilisticEngine(), width=4)
    east = Position(1, 0)
    north = Position(0, 1)
    diagonal = Position(1, 1)
    kb.tell(START, [])
    kb.tell(north, [Percept.BREEZE, Percept.STENCH])
    kb.tell(east, [Percept.BREEZE, Percept.WUMPUS_MOVED])

    assert kb.breezes == {START: False, north: True, east: True}
    assert kb.stenches == {east: False}
    assert kb.pit_evidence == {START: False, north: False, east: False}
    assert kb.network.pit_priors[START] == 0
    assert set(kb.network.breeze_parents[east]) == {START, diagonal, Position(2, 0)}
    pits = dict.fromkeys(kb.network.breeze_parents[east], False)
    assert kb.network.breeze_probability(east, pits) == 0
    pits[diagonal] = True
    assert kb.network.breeze_probability(east, pits) == 1
    assert kb.ask(north) == 0
    assert kb.ask(diagonal) == pytest.approx(0.2)

    kb.reset()
    assert kb.breezes == kb.stenches == {}
    assert kb.pit_evidence == {START: False}


def test_ambiente_sinaliza_movimento_apenas_no_turno_em_que_ocorre():
    env = WumpusEnvironment()
    env.reset(WorldConfig(size=4, seed=6, wumpus_move_every=2))

    assert Percept.WUMPUS_MOVED not in env.percepts()
    assert Percept.WUMPUS_MOVED not in env.step(Action.TURN_RIGHT)
    assert Percept.WUMPUS_MOVED in env.step(Action.TURN_LEFT)
    assert Percept.WUMPUS_MOVED in env.percepts()
    assert Percept.WUMPUS_MOVED not in env.step(Action.TURN_RIGHT)
