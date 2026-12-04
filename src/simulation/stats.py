"""Agregação dos resultados por agente (tarefa 7.A.5).

Além do resumo geral, separamos os mundos com e sem caminho seguro até o
ouro. A taxa de vitória nos mundos com caminho seguro é o "teto" que o
agente lógico consegue alcançar; nos outros, só arriscando.
"""

import statistics
from dataclasses import asdict, dataclass

from src.simulation.metrics import EpisodeOutcome, EpisodeResult


@dataclass(frozen=True)
class AgentSummary:
    agent: str
    episodes: int
    wins: int
    win_rate: float
    mean_score: float
    std_score: float           # desvio padrão amostral (0 com 1 episódio)
    pit_death_rate: float
    wumpus_death_rate: float
    left_without_gold_rate: float
    step_limit_rate: float
    timeout_rate: float
    mean_steps: float
    mean_cells_explored: float
    mean_decision_seconds: float
    mean_inferences: float | None
    solvable_episodes: int
    solvable_win_rate: float | None    # None se não teve nenhum mundo desse tipo
    unsolvable_win_rate: float | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _rate(results: list[EpisodeResult], outcome: EpisodeOutcome) -> float:
    return sum(r.outcome is outcome for r in results) / len(results)


def _win_rate(results: list[EpisodeResult]) -> float | None:
    return sum(r.won for r in results) / len(results) if results else None


def summarize_agent(agent: str, results: list[EpisodeResult]) -> AgentSummary:
    if not results:
        raise ValueError(f"nenhum episódio para {agent!r}")
    scores = [r.score for r in results]
    inferences = [r.inferences for r in results if r.inferences is not None]
    solvable = [r for r in results if r.solvable]
    unsolvable = [r for r in results if not r.solvable]
    # tempo médio por decisão considerando todas as decisões, não a média das médias
    total_steps = sum(r.steps for r in results)
    total_time = sum(r.mean_decision_seconds * r.steps for r in results)

    return AgentSummary(
        agent=agent,
        episodes=len(results),
        wins=sum(r.won for r in results),
        win_rate=_rate(results, EpisodeOutcome.WIN),
        mean_score=statistics.fmean(scores),
        std_score=statistics.stdev(scores) if len(scores) > 1 else 0.0,
        pit_death_rate=_rate(results, EpisodeOutcome.FELL_IN_PIT),
        wumpus_death_rate=_rate(results, EpisodeOutcome.EATEN_BY_WUMPUS),
        left_without_gold_rate=_rate(results, EpisodeOutcome.LEFT_WITHOUT_GOLD),
        step_limit_rate=_rate(results, EpisodeOutcome.STEP_LIMIT),
        timeout_rate=_rate(results, EpisodeOutcome.TIMEOUT),
        mean_steps=statistics.fmean(r.steps for r in results),
        mean_cells_explored=statistics.fmean(r.cells_explored for r in results),
        mean_decision_seconds=total_time / total_steps if total_steps else 0.0,
        mean_inferences=statistics.fmean(inferences) if inferences else None,
        solvable_episodes=len(solvable),
        solvable_win_rate=_win_rate(solvable),
        unsolvable_win_rate=_win_rate(unsolvable),
    )


def summarize(results: list[EpisodeResult]) -> list[AgentSummary]:
    """Um resumo por agente, na ordem em que os agentes aparecem nos resultados."""
    by_agent: dict[str, list[EpisodeResult]] = {}
    for result in results:
        by_agent.setdefault(result.agent, []).append(result)
    return [summarize_agent(agent, episodes) for agent, episodes in by_agent.items()]
