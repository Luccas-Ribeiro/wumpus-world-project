"""Agentes que o benchmark sabe criar.

Pra colocar um agente novo no benchmark (ex.: o lógico da fase 5), é só
registrar aqui uma função que recebe (spec, seed) e devolve o agente:

    AGENT_BUILDERS["Agente Lógico"] = lambda spec, seed: LogicalAgent(
        create_logical_engine(spec.engine), fallback=spec.option("fallback", "voltar")
    )

O seed é o do episódio, pra agentes com aleatoriedade também serem
reproduzíveis.

Se o agente tiver um atributo `engine` com `stats` (como os motores da
fase 4), o runner já pega o número de inferências de cada episódio.
"""

from collections.abc import Callable

from src.agents.agent_base import Agent
from src.agents.logical_agent import LogicalAgent
from src.agents.random_agent import RandomAgent
from src.inference.logical import create_logical_engine
from src.simulation.benchmark_config import AgentSpec

type AgentBuilder = Callable[[AgentSpec, int], Agent]

AGENT_BUILDERS: dict[str, AgentBuilder] = {
    RandomAgent.name: lambda spec, seed: RandomAgent(seed=seed),
    LogicalAgent.name: lambda spec, seed: LogicalAgent(
        engine=create_logical_engine(spec.engine or "DPLL"),
        fallback=str(spec.option("fallback", "conservative")),
    ),
}


def build_agent(spec: AgentSpec, seed: int) -> Agent:
    try:
        builder = AGENT_BUILDERS[spec.agent]
    except KeyError:
        options = ", ".join(AGENT_BUILDERS)
        raise ValueError(f"agente desconhecido: {spec.agent!r} (opções: {options})") from None
    return builder(spec, seed)
