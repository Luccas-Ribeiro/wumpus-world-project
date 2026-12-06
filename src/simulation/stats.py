"""Agregação dos resultados por agente (tarefa 7.A.5).

Além do resumo geral, separamos os mundos com e sem caminho seguro até o
ouro. A taxa de vitória nos mundos com caminho seguro é o "teto" que o
agente lógico consegue alcançar; nos outros, só arriscando.
"""

import math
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
    survival_rate: float = 0.0
    median_score: float = 0.0
    min_score: int = 0
    max_score: int = 0
    mean_win_steps: float | None = None
    arrow_usage_rate: float = 0.0
    wumpus_kill_rate: float = 0.0
    arrow_accuracy: float | None = None
    gold_without_win_rate: float = 0.0
    max_decision_seconds: float = 0.0
    p95_decision_seconds: float = 0.0
    mean_inferences_per_step: float | None = None
    mean_queries: float | None = None
    mean_engine_seconds: float | None = None
    total_limit_hits: int | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class SeedComparison:
    """Resultado pareado de dois modelos em uma mesma seed."""

    seed: int
    solvable: bool
    outcome_a: EpisodeOutcome
    outcome_b: EpisodeOutcome
    score_a: int
    score_b: int
    steps_a: int
    steps_b: int

    @property
    def score_diff(self) -> int:
        return self.score_a - self.score_b


@dataclass(frozen=True)
class DuelComparison:
    """Comparação direta (1v1) entre dois agentes nas mesmas seeds."""

    summary_a: AgentSummary
    summary_b: AgentSummary
    common_seeds: int
    both_won: int
    only_a_won: int
    only_b_won: int
    neither_won: int
    a_higher_score: int
    b_higher_score: int
    tied_score: int
    mean_score_diff: float
    notable_seeds: tuple[SeedComparison, ...]


def _rate(results: list[EpisodeResult], outcome: EpisodeOutcome) -> float:
    return sum(r.outcome is outcome for r in results) / len(results)


def _win_rate(results: list[EpisodeResult]) -> float | None:
    return sum(r.won for r in results) / len(results) if results else None


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def summarize_agent(agent: str, results: list[EpisodeResult]) -> AgentSummary:
    if not results:
        raise ValueError(f"nenhum episódio para {agent!r}")
    count = len(results)
    scores = [r.score for r in results]
    inferences = [r.inferences for r in results if r.inferences is not None]
    queries = [r.queries for r in results if r.queries is not None]
    engine_seconds = [r.engine_seconds for r in results if r.engine_seconds is not None]
    limit_hits = [r.limit_hits for r in results if r.limit_hits is not None]
    solvable = [r for r in results if r.solvable]
    unsolvable = [r for r in results if not r.solvable]
    win_steps = [r.steps for r in results if r.won]
    # tempo médio por decisão considerando todas as decisões, não a média das médias
    total_steps = sum(r.steps for r in results)
    total_time = sum(r.mean_decision_seconds * r.steps for r in results)
    arrows_fired = sum(r.arrows_used for r in results)
    wumpus_kills = sum(r.killed_wumpus for r in results)

    win_rate = _rate(results, EpisodeOutcome.WIN)
    left_rate = _rate(results, EpisodeOutcome.LEFT_WITHOUT_GOLD)
    inferences_with_steps = [r for r in results if r.inferences is not None and r.steps > 0]
    if inferences_with_steps:
        inf_per_step: float | None = (
            sum(r.inferences or 0 for r in inferences_with_steps)
            / sum(r.steps for r in inferences_with_steps)
        )
    else:
        inf_per_step = None

    return AgentSummary(
        agent=agent,
        episodes=count,
        wins=sum(r.won for r in results),
        win_rate=win_rate,
        mean_score=statistics.fmean(scores),
        std_score=statistics.stdev(scores) if count > 1 else 0.0,
        pit_death_rate=_rate(results, EpisodeOutcome.FELL_IN_PIT),
        wumpus_death_rate=_rate(results, EpisodeOutcome.EATEN_BY_WUMPUS),
        left_without_gold_rate=left_rate,
        step_limit_rate=_rate(results, EpisodeOutcome.STEP_LIMIT),
        timeout_rate=_rate(results, EpisodeOutcome.TIMEOUT),
        mean_steps=statistics.fmean(r.steps for r in results),
        mean_cells_explored=statistics.fmean(r.cells_explored for r in results),
        mean_decision_seconds=total_time / total_steps if total_steps else 0.0,
        mean_inferences=statistics.fmean(inferences) if inferences else None,
        solvable_episodes=len(solvable),
        solvable_win_rate=_win_rate(solvable),
        unsolvable_win_rate=_win_rate(unsolvable),
        survival_rate=win_rate + left_rate,
        median_score=float(statistics.median(scores)),
        min_score=min(scores),
        max_score=max(scores),
        mean_win_steps=statistics.fmean(win_steps) if win_steps else None,
        arrow_usage_rate=sum(r.arrows_used > 0 for r in results) / count,
        wumpus_kill_rate=wumpus_kills / count,
        arrow_accuracy=wumpus_kills / arrows_fired if arrows_fired else None,
        gold_without_win_rate=sum(r.got_gold and not r.won for r in results) / count,
        max_decision_seconds=max((r.max_decision_seconds for r in results), default=0.0),
        p95_decision_seconds=_percentile([r.mean_decision_seconds for r in results], 0.95),
        mean_inferences_per_step=inf_per_step,
        mean_queries=statistics.fmean(queries) if queries else None,
        mean_engine_seconds=statistics.fmean(engine_seconds) if engine_seconds else None,
        total_limit_hits=sum(limit_hits) if limit_hits else None,
    )


def summarize(results: list[EpisodeResult]) -> list[AgentSummary]:
    """Um resumo por agente, na ordem em que os agentes aparecem nos resultados."""
    by_agent: dict[str, list[EpisodeResult]] = {}
    for result in results:
        by_agent.setdefault(result.agent, []).append(result)
    return [summarize_agent(agent, episodes) for agent, episodes in by_agent.items()]


def compare_pair(
    results: list[EpisodeResult],
    agent_a: str,
    agent_b: str,
    *,
    max_notable: int = 12,
) -> DuelComparison:
    """Compara dois agentes diretamente nas seeds em comum."""
    episodes_a = [r for r in results if r.agent == agent_a]
    episodes_b = [r for r in results if r.agent == agent_b]
    summary_a = summarize_agent(agent_a, episodes_a)
    summary_b = summarize_agent(agent_b, episodes_b)

    by_seed_a = {r.seed: r for r in episodes_a}
    by_seed_b = {r.seed: r for r in episodes_b}
    common = sorted(by_seed_a.keys() & by_seed_b.keys())

    both_won = only_a_won = only_b_won = neither_won = 0
    a_higher = b_higher = tied = 0
    diffs: list[int] = []
    comparisons: list[SeedComparison] = []

    for seed in common:
        ra = by_seed_a[seed]
        rb = by_seed_b[seed]
        if ra.won and rb.won:
            both_won += 1
        elif ra.won:
            only_a_won += 1
        elif rb.won:
            only_b_won += 1
        else:
            neither_won += 1

        if ra.score > rb.score:
            a_higher += 1
        elif rb.score > ra.score:
            b_higher += 1
        else:
            tied += 1

        diffs.append(ra.score - rb.score)
        comparisons.append(
            SeedComparison(
                seed=seed,
                solvable=ra.solvable,
                outcome_a=ra.outcome,
                outcome_b=rb.outcome,
                score_a=ra.score,
                score_b=rb.score,
                steps_a=ra.steps,
                steps_b=rb.steps,
            )
        )

    def _priority(item: SeedComparison) -> tuple[int, int, int]:
        win_mismatch = int((item.outcome_a is EpisodeOutcome.WIN) != (item.outcome_b is EpisodeOutcome.WIN))
        has_timeout = int(
            item.outcome_a is EpisodeOutcome.TIMEOUT or item.outcome_b is EpisodeOutcome.TIMEOUT
        )
        return (win_mismatch, has_timeout, abs(item.score_diff))

    notable = sorted(
        (c for c in comparisons if c.outcome_a != c.outcome_b or c.score_diff != 0),
        key=lambda c: (_priority(c), -c.seed),
        reverse=True,
    )[:max_notable]

    return DuelComparison(
        summary_a=summary_a,
        summary_b=summary_b,
        common_seeds=len(common),
        both_won=both_won,
        only_a_won=only_a_won,
        only_b_won=only_b_won,
        neither_won=neither_won,
        a_higher_score=a_higher,
        b_higher_score=b_higher,
        tied_score=tied,
        mean_score_diff=statistics.fmean(diffs) if diffs else 0.0,
        notable_seeds=tuple(notable),
    )
