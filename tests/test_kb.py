import pytest

from src.core.config import WorldConfig
from src.core.environment import WumpusEnvironment
from src.core.generator import START
from src.core.models import Action, Percept, Position
from src.inference.base import LogicalEngine, ProbabilistEngine
from src.kb import logical_kb, probabilistic_kb


class DummyLogicalEngine(LogicalEngine):
    def entails(self, kb, query: Position) -> bool:
        literal = logical_kb.Literal
        clauses = set(kb.clauses)
        return (
            frozenset((~literal.at("P", query),)) in clauses
            and frozenset((~literal.at("W", query),)) in clauses
        )


class DummyProbabilisticEngine(ProbabilistEngine):
    def probability_of_pit(self, kb, query: Position) -> float:
        if query in kb.pit_evidence:
            return float(kb.pit_evidence[query])
        return kb.network.pit_priors[query]


def test_axiomas_logicos_em_grade_retangular():
    kb = logical_kb.LogicalKB(DummyLogicalEngine(), width=3, height=2)
    literal = logical_kb.Literal
    clauses = set(kb.clauses)

    assert kb.ask(START)
    assert not kb.ask(Position(2, 1))
    assert frozenset((~literal("B_2_1"), literal("P_1_1"), literal("P_2_0"))) in clauses
    assert frozenset((literal("B_2_1"), ~literal("P_1_1"))) in clauses
    assert frozenset((~literal("S_2_1"), literal("W_1_1"), literal("W_2_0"))) in clauses
    assert frozenset((literal("S_2_1"), ~literal("W_2_0"))) in clauses
    assert frozenset((~literal("W_2_1"), ~literal("W_2_0"))) in clauses
    assert frozenset(
        literal(name) for name in ("W_0_0", "W_1_0", "W_2_0", "W_0_1", "W_1_1", "W_2_1")
    ) in clauses


def test_movimento_remove_fatos_antigos_sobre_wumpus_e_preserva_pocos():
    kb = logical_kb.LogicalKB(DummyLogicalEngine(), width=4)
    literal = logical_kb.Literal
    previous = Position(1, 0)
    current = Position(1, 1)
    kb.tell(previous, [Percept.BREEZE, Percept.STENCH])
    assert kb.ask(previous)
    assert frozenset((literal("S_1_0"),)) in kb.clauses

    kb.tell(current, [Percept.WUMPUS_MOVED])
    clauses = set(kb.clauses)
    assert frozenset((literal("B_1_0"),)) in clauses
    assert frozenset((~literal("P_1_0"),)) in clauses
    assert frozenset((~literal("W_1_0"),)) not in clauses
    assert frozenset((~literal("W_0_0"),)) not in clauses
    assert frozenset((literal("S_1_0"),)) not in clauses
    assert frozenset((~literal("S_1_1"),)) in clauses
    assert kb.ask(current)


def test_grito_remove_wumpus_vivo_e_reset_restaura_estado_inicial():
    kb = logical_kb.LogicalKB(DummyLogicalEngine(), width=3, height=2)
    literal = logical_kb.Literal
    current = Position(1, 0)
    kb.tell(current, [Percept.STENCH])
    kb.tell(current, [Percept.SCREAM])
    clauses = set(kb.clauses)

    assert all(
        frozenset((~literal.at("W", Position(x, y)),)) in clauses
        for y in range(2) for x in range(3)
    )
    assert frozenset(
        literal.at("W", Position(x, y)) for y in range(2) for x in range(3)
    ) not in clauses
    assert frozenset((literal("S_1_0"),)) not in clauses

    kb.reset()
    assert kb.ask(START)
    assert frozenset((~literal("W_2_1"),)) not in kb.clauses
    assert frozenset((~literal("P_1_0"),)) not in kb.clauses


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
