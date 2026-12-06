"""Roda os episódios do benchmark sem interface (tarefa 7.A.3).

O progresso é avisado por callback, assim a GUI (7.B) consegue mostrar a
barra sem o runner saber nada de Textual.

Sobre o limite de tempo por decisão: em Python não dá pra matar uma chamada
no meio de forma segura, então medimos o tempo de cada act() e, se passou
do limite, o episódio acaba ali como TIMEOUT. Uma decisão lenta ainda
termina, mas o benchmark não fica preso num agente lento pelo resto do
episódio. Os motores lógicos também têm limite próprio (ex.: a Resolução
desiste depois de 2s).
"""

import time
from collections.abc import Callable

from src.agents.agent_base import Agent
from src.core.environment import DEATH_PENALTY, WumpusEnvironment
from src.core.generator import has_safe_path
from src.inference.base import InferenceTimeoutError
from src.simulation.agents import build_agent
from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig
from src.simulation.metrics import EpisodeOutcome, EpisodeResult
from src.simulation.seeds import benchmark_seeds

# recebe (episódios terminados, total)
type ProgressCallback = Callable[[int, int], None]


def run_benchmark(
    config: BenchmarkConfig,
    on_progress: ProgressCallback | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> list[EpisodeResult]:
    """Joga todos os seeds com todos os agentes e devolve um resultado por episódio."""
    seeds = benchmark_seeds(config)
    total = len(seeds) * len(config.agents)
    results: list[EpisodeResult] = []
    for spec in config.agents:
        for seed in seeds:
            if is_cancelled is not None and is_cancelled():
                return results
            agent = build_agent(spec, seed, config)
            results.append(run_episode(config, spec, agent, seed))
            if on_progress is not None:
                on_progress(len(results), total)
    return results


def _engine_stat(agent: Agent, attr: str) -> int | float | None:
    stats = getattr(getattr(agent, "engine", None), "stats", None)
    value = getattr(stats, attr, None)
    return value if isinstance(value, (int, float)) else None


def _delta_int(before: int | float | None, after: int | float | None) -> int | None:
    if after is None:
        return None
    return int(after) - int(before or 0)


def _delta_float(before: int | float | None, after: int | float | None) -> float | None:
    if after is None:
        return None
    return max(0.0, float(after) - float(before or 0.0))


def _set_engine_deadline(agent: Agent, deadline: float | None) -> None:
    engine = getattr(agent, "engine", None)
    setter = getattr(engine, "set_deadline", None)
    if callable(setter):
        setter(deadline)


def run_episode(config: BenchmarkConfig, spec: AgentSpec, agent: Agent, seed: int) -> EpisodeResult:
    env = WumpusEnvironment()
    env.reset(config.world_config(seed))
    agent.reset(config.size)

    solvable = has_safe_path(env.layout())
    inferences_before = _engine_stat(agent, "inferences")
    queries_before = _engine_stat(agent, "queries")
    seconds_before = _engine_stat(agent, "seconds")
    limit_hits_before = _engine_stat(agent, "limit_hits")
    explored = {env.agent_position()}
    decision_times: list[float] = []
    percepts = env.percepts()
    outcome: EpisodeOutcome | None = None

    while not env.is_over():
        if len(decision_times) >= config.max_steps:
            outcome = EpisodeOutcome.STEP_LIMIT
            break

        start = time.perf_counter()
        deadline = (
            start + config.decision_time_limit
            if config.decision_time_limit is not None
            else None
        )
        _set_engine_deadline(agent, deadline)
        timed_out = False
        try:
            action = agent.act(percepts)
        except InferenceTimeoutError:
            timed_out = True
            action = None
        finally:
            _set_engine_deadline(agent, None)
        elapsed = time.perf_counter() - start
        decision_times.append(elapsed)

        if timed_out or (
            config.decision_time_limit is not None and elapsed > config.decision_time_limit
        ):
            outcome = EpisodeOutcome.TIMEOUT
            break

        assert action is not None
        percepts = env.step(action)
        explored.add(env.agent_position())

    if outcome is None:
        env_outcome = env.outcome()
        assert env_outcome is not None  # o laço só sai sem outcome quando o ambiente terminou
        outcome = EpisodeOutcome.from_environment(env_outcome)

    inferences = _delta_int(inferences_before, _engine_stat(agent, "inferences"))
    queries = _delta_int(queries_before, _engine_stat(agent, "queries"))
    engine_seconds = _delta_float(seconds_before, _engine_stat(agent, "seconds"))
    limit_hits = _delta_int(limit_hits_before, _engine_stat(agent, "limit_hits"))
    final_score = env.score() + (DEATH_PENALTY if outcome is EpisodeOutcome.TIMEOUT else 0)

    return EpisodeResult(
        agent=spec.label,
        seed=seed,
        outcome=outcome,
        solvable=solvable,
        score=final_score,
        steps=len(decision_times),
        arrows_used=1 - env.arrows_left(),
        cells_explored=len(explored),
        inferences=inferences,
        mean_decision_seconds=sum(decision_times) / len(decision_times) if decision_times else 0.0,
        max_decision_seconds=max(decision_times, default=0.0),
        killed_wumpus=env.wumpus_position() is None,
        got_gold=env.has_gold(),
        queries=queries,
        engine_seconds=engine_seconds,
        limit_hits=limit_hits,
    )
