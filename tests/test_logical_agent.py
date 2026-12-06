
import pytest

from src.agents.logical_agent import LogicalAgent
from src.core.config import WorldConfig
from src.core.environment import Outcome, WumpusEnvironment
from src.core.models import Action, Direction, Percept, Position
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
    agent.position = Position(0, 0)
    agent.direction = Direction.NORTH
    agent.has_arrow = False
    agent.kb.ask_wumpus = lambda position: position == Position(0, 1)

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


def test_agent_turns_to_aim_when_wumpus_proven_in_other_direction(agent):
    agent.position = Position(0, 0)
    agent.direction = Direction.NORTH
    agent.kb.ask_wumpus = lambda position: position == Position(2, 0)

    action = agent._try_shoot()

    assert action == Action.TURN_RIGHT
    assert agent.direction == Direction.EAST
    assert agent.has_arrow is True


def test_moving_wumpus_rechecks_visited_cells(agent):
    # Visita (0, 0) e (0, 1) sem percepções; depois Wumpus se move e há fedor em (0, 1).
    agent.kb.tell(Position(0, 0), [])
    agent.position = Position(0, 1)
    agent.visited.add(Position(0, 1))
    agent.direction = Direction.SOUTH

    agent.kb.tell(Position(0, 1), [Percept.WUMPUS_MOVED, Percept.STENCH])

    # (0, 0) foi visitada antes, mas agora o Wumpus pode estar lá.
    assert agent._is_safe(Position(0, 0)) is False


def test_conservative_agent_never_walks_into_pit_or_wumpus_even_when_moving():
    for wumpus_k in (1, 100):
        for seed in range(30):
            env = WumpusEnvironment()
            env.reset(WorldConfig(size=4, seed=seed, wumpus_move_every=wumpus_k))
            agent = LogicalAgent(engine=DPLLEngine(), fallback="conservative")
            agent.reset(4)

            for _ in range(100):
                if env.is_over():
                    break
                wumpus_before = env.wumpus_position()
                action = agent.act(env.percepts())
                env.step(action)

                assert env.outcome() is not Outcome.FELL_IN_PIT
                if env.outcome() is Outcome.EATEN_BY_WUMPUS:
                    # Só é aceitável se o Wumpus caminhou até o agente, nunca o agente
                    # avançando sobre uma célula onde o Wumpus já estava.
                    assert not (
                        action is Action.FORWARD
                        and env.agent_position() == wumpus_before
                    ), f"Agente avançou sobre o Wumpus na seed={seed}, k={wumpus_k}"


def test_logical_agent_is_deterministic_for_same_seed():
    def run_actions() -> list[Action]:
        env = WumpusEnvironment()
        env.reset(WorldConfig(size=4, seed=7, wumpus_move_every=100))
        agent = LogicalAgent(engine=DPLLEngine(), fallback="conservative")
        agent.reset(4)
        actions: list[Action] = []
        for _ in range(50):
            if env.is_over():
                break
            action = agent.act(env.percepts())
            actions.append(action)
            env.step(action)
        return actions

    assert run_actions() == run_actions()


def test_moving_wumpus_returns_home_step_by_step_without_loop_on_seed_34140180():
    env = WumpusEnvironment()
    env.reset(WorldConfig(size=8, seed=34140180))
    agent = LogicalAgent(engine=DPLLEngine(), fallback="conservative")
    agent.reset(8)

    for _ in range(100):
        if env.is_over():
            break
        wumpus_before = env.wumpus_position()
        action = agent.act(env.percepts())
        env.step(action)

        assert env.outcome() is not Outcome.FELL_IN_PIT
        if env.outcome() is Outcome.EATEN_BY_WUMPUS:
            assert not (
                action is Action.FORWARD
                and env.agent_position() == wumpus_before
            )

    assert env.is_over() is True


def test_risky_agent_explores_known_no_pit_cells_before_risking_breeze_cell():
    env = WumpusEnvironment()
    env.reset(WorldConfig(size=8, seed=34140180))
    agent = LogicalAgent(engine=DPLLEngine(), fallback="risky")
    agent.reset(8)

    # T0: em (0, 0) sem percepções -> avança para (0, 1).
    action0 = agent.act(env.percepts())
    env.step(action0)
    assert env.agent_position() == Position(0, 1)

    # T1: em (0, 1) sente brisa; em vez de pular no poço (0, 2), deve girar para
    # voltar a (0, 0) e explorar (1, 0), já provada livre de poço.
    action1 = agent.act(env.percepts())
    env.step(action1)
    assert action1 in {Action.TURN_LEFT, Action.TURN_RIGHT}
    assert env.is_over() is False