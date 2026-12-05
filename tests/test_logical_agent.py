
import pytest

from src.agents.logical_agent import LogicalAgent
from src.core.models import Action, Percept, Position, Direction
from src.inference.logical import (
    DPLLEngine,
    ResolutionEngine,
    ForwardChainingEngine,
)


@pytest.fixture
def agent():
    instance = LogicalAgent(engine=DPLLEngine())
    instance.reset(size=4)
    return instance


def test_logical_agent_initialization():
    agent = LogicalAgent(engine=DPLLEngine())

    assert agent.name == "Agente Lógico"
    assert agent.position == Position(0, 0)


def test_logical_agent_reset():
    agent = LogicalAgent(engine=DPLLEngine())
    agent.reset(size=5)

    assert agent.position == Position(0, 0)
    assert agent.direction == Direction.NORTH
    assert agent.has_gold is False
    assert agent.has_arrow is True
    assert agent.kb is not None


def test_act_before_reset_raises_error():
    agent = LogicalAgent(engine=DPLLEngine())

    with pytest.raises(RuntimeError):
        agent.act([])


def test_grab_gold_when_glitter_is_perceived(agent):
    action = agent.act([Percept.GLITTER])

    assert action == Action.GRAB
    assert agent.has_gold is True


def test_agent_returns_to_start_after_getting_gold(agent):
    agent.position = Position(0, 0)
    agent.has_gold = True

    action = agent.act([])

    assert action == Action.CLIMB


def test_agent_does_not_climb_away_from_start(agent):
    agent.position = Position(1, 0)
    agent.has_gold = True

    action = agent.act([])

    assert action != Action.CLIMB


def test_conservative_fallback_does_not_enter_unknown_cell(agent):
    agent.fallback = "conservative"

    agent.kb.ask = lambda position: position == Position(0, 0)
    agent.kb.ask_wumpus = lambda position: False

    action = agent.act([])

    assert action in {
        Action.TURN_LEFT,
        Action.TURN_RIGHT,
        Action.CLIMB,
    }
    assert agent.position == Position(0, 0)


def test_risky_fallback_can_target_unknown_frontier():
    agent = LogicalAgent(
        engine=DPLLEngine(),
        fallback="risky",
    )
    agent.reset(size=4)

    agent.kb.ask = lambda position: position == Position(0, 0)
    agent.kb.ask_wumpus = lambda position: False

    action = agent.act([])

    assert action in {
        Action.FORWARD,
        Action.TURN_LEFT,
        Action.TURN_RIGHT,
    }


def test_agent_tracks_position_after_forward(agent):
    agent.direction = Direction.NORTH

    agent._execute(Action.FORWARD)

    assert agent.position == Position(0, 1)


def test_agent_tracks_direction_after_turning_left(agent):
    agent.direction = Direction.NORTH

    agent._execute(Action.TURN_LEFT)

    assert agent.direction == Direction.WEST


def test_agent_tracks_direction_after_turning_right(agent):
    agent.direction = Direction.NORTH

    agent._execute(Action.TURN_RIGHT)

    assert agent.direction == Direction.EAST


def test_agent_consumes_arrow_after_shooting(agent):
    agent._execute(Action.SHOOT)

    assert agent.has_arrow is False


def test_agent_does_not_shoot_without_arrow(agent):
    agent.has_arrow = False

    action = agent._try_shoot()

    assert action is None


def test_agent_does_not_shoot_without_proven_wumpus(agent):
    agent.kb.ask_wumpus = lambda position: False

    action = agent._try_shoot()

    assert action is None


def test_agent_shoots_when_wumpus_is_proven_in_front(agent):
    agent.position = Position(0, 0)
    agent.direction = Direction.NORTH

    agent.kb.ask_wumpus = lambda position: position == Position(0, 1)

    action = agent._try_shoot()

    assert action == Action.SHOOT
    assert agent.has_arrow is False


def test_agent_does_not_shoot_after_wumpus_death(agent):
    agent.kb.tell(Position(0, 0), [Percept.SCREAM])

    action = agent._try_shoot()

    assert action is None


def test_agent_supports_dpll_engine():
    agent = LogicalAgent(engine=DPLLEngine())
    agent.reset(size=4)

    assert agent.act([]) in Action


def test_agent_supports_resolution_engine():
    agent = LogicalAgent(engine=ResolutionEngine())
    agent.reset(size=4)

    assert agent.act([]) in Action


def test_agent_supports_forward_chaining_engine():
    agent = LogicalAgent(engine=ForwardChainingEngine())
    agent.reset(size=4)

    assert agent.act([]) in Action


def test_agent_rejects_invalid_fallback():
    with pytest.raises(ValueError):
        LogicalAgent(engine=DPLLEngine(), fallback="invalid")