"""Agentes que o benchmark sabe criar.

Pra colocar um agente novo no benchmark, é só registrar aqui uma função que
recebe `(spec, seed, config)` e devolve o agente:

    AGENT_BUILDERS["Agente Lógico"] = lambda spec, seed, config: LogicalAgent(
        create_logical_engine(spec.engine or DEFAULT_LOGICAL_ENGINE),
        fallback=str(spec.option("fallback", "conservative")),
    )

O `seed` é o do episódio, pra agentes com aleatoriedade também serem
reproduzíveis. O `config` permite derivar parâmetros do mundo (como `pit_prior`).

Se o agente tiver um atributo `engine` com `stats` (motores lógicos e
probabilísticos já têm), o runner pega o número de inferências de cada episódio.
"""

from collections.abc import Callable

from src.agents.agent_base import Agent
from src.agents.logical_agent import LogicalAgent
from src.agents.probabilistic_agent import (
    DEFAULT_RISK_THRESHOLD,
    DEFAULT_SHOOT_THRESHOLD,
    ProbabilisticAgent,
)
from src.agents.random_agent import RandomAgent
from src.core.config import DEFAULT_PIT_RATIO
from src.inference.logical import DEFAULT_LOGICAL_ENGINE, create_logical_engine
from src.inference.probabilistic import (
    DEFAULT_PROBABILISTIC_ENGINE,
    create_probabilistic_engine,
)
from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig

type AgentBuilder = Callable[[AgentSpec, int, BenchmarkConfig | None], Agent]


def _probabilistic_pit_prior(
    spec: AgentSpec,
    seed: int,
    config: BenchmarkConfig | None,
) -> float:
    explicit = spec.option("pit_prior")
    if explicit is not None:
        return float(explicit)
    if config is not None:
        world = config.world_config(seed)
        return world.resolved_pit_count() / world.free_cells()
    return DEFAULT_PIT_RATIO


def _build_probabilistic(
    spec: AgentSpec,
    seed: int,
    config: BenchmarkConfig | None,
) -> ProbabilisticAgent:
    return ProbabilisticAgent(
        engine=create_probabilistic_engine(spec.engine or DEFAULT_PROBABILISTIC_ENGINE),
        risk_threshold=float(spec.option("risk_threshold", DEFAULT_RISK_THRESHOLD)),
        shoot_threshold=float(spec.option("shoot_threshold", DEFAULT_SHOOT_THRESHOLD)),
        pit_prior=_probabilistic_pit_prior(spec, seed, config),
    )


AGENT_BUILDERS: dict[str, AgentBuilder] = {
    RandomAgent.name: lambda spec, seed, _config: RandomAgent(seed=seed),
    LogicalAgent.name: lambda spec, seed, _config: LogicalAgent(
        engine=create_logical_engine(spec.engine or DEFAULT_LOGICAL_ENGINE),
        fallback=str(spec.option("fallback", "conservative")),
    ),
    ProbabilisticAgent.name: _build_probabilistic,
}


def build_agent(
    spec: AgentSpec,
    seed: int,
    config: BenchmarkConfig | None = None,
) -> Agent:
    try:
        builder = AGENT_BUILDERS[spec.agent]
    except KeyError:
        options = ", ".join(AGENT_BUILDERS)
        raise ValueError(f"agente desconhecido: {spec.agent!r} (opções: {options})") from None
    return builder(spec, seed, config)
