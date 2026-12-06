"""Testes do benchmark sem interface (fase 7.A)."""

import time
from dataclasses import replace

import pytest

from src.agents.agent_base import Agent
from src.core.environment import DEATH_PENALTY
from src.core.models import Action, Percept
from src.inference.base import LogicalEngine
from src.simulation import agents as agent_registry
from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig
from src.simulation.metrics import EpisodeOutcome, EpisodeResult
from src.simulation.runner import run_benchmark
from src.simulation.seeds import benchmark_seeds
from src.simulation.stats import compare_pair, summarize, summarize_agent
from src.simulation.storage import (
    list_benchmarks,
    load_benchmark,
    load_benchmark_metadata,
    save_benchmark,
)

RANDOM = AgentSpec("Agente Aleatório")


def config(**changes) -> BenchmarkConfig:
    base = BenchmarkConfig(size=4, episodes=20, agents=(RANDOM,), max_steps=200)
    return replace(base, **changes)


def without_times(results: list[EpisodeResult]) -> list[EpisodeResult]:
    # o tempo muda de uma rodada pra outra, o resto tem que ser igual
    return [replace(r, mean_decision_seconds=0.0, max_decision_seconds=0.0) for r in results]


class ClimbAgent(Agent):
    """Sai da caverna na primeira jogada."""

    name = "Sai logo"

    def reset(self, size: int) -> None:
        pass

    def act(self, percepts: list[Percept]) -> Action:
        return Action.CLIMB


class SlowAgent(ClimbAgent):
    name = "Lento"

    def act(self, percepts: list[Percept]) -> Action:
        time.sleep(0.05)
        return Action.TURN_LEFT


class FakeEngine:
    class stats:
        inferences = 0


class CountingAgent(ClimbAgent):
    """Finge que faz 5 inferências por decisão, como se tivesse um motor."""

    name = "Contador"

    def __init__(self) -> None:
        self.engine = FakeEngine()
        self.engine.stats = FakeEngine.stats()

    def act(self, percepts: list[Percept]) -> Action:
        self.engine.stats.inferences += 5
        return Action.TURN_LEFT if self.engine.stats.inferences < 15 else Action.CLIMB


@pytest.fixture
def fake_agents(monkeypatch):
    builders = dict(agent_registry.AGENT_BUILDERS)
    builders[ClimbAgent.name] = lambda spec, seed, _config: ClimbAgent()
    builders[SlowAgent.name] = lambda spec, seed, _config: SlowAgent()
    builders[CountingAgent.name] = lambda spec, seed, _config: CountingAgent()
    monkeypatch.setattr(agent_registry, "AGENT_BUILDERS", builders)


def test_seeds_em_faixa_ou_lista_explicita():
    assert benchmark_seeds(config(episodes=3, first_seed=10)) == (10, 11, 12)
    assert benchmark_seeds(config(episodes=2, seeds=(7, 99))) == (7, 99)


def test_config_recusa_valores_invalidos():
    for bad in (
        dict(size=3),
        dict(episodes=0),
        dict(agents=()),
        dict(pit_count=2, pit_ratio=0.3),
        dict(pit_ratio=1.5),
        dict(seeds=(1, 2)),
        dict(max_steps=0),
        dict(decision_time_limit=0),
        dict(decision_time_limit=float("nan")),
        dict(decision_time_limit=float("inf")),
        dict(agents=(RANDOM, RANDOM)),
        dict(pit_count=999),
    ):
        with pytest.raises(ValueError):
            config(**bad)


def test_proporcao_de_pocos_igual_a_tela_de_configuracao():
    assert config().world_config(1).pit_count is None  # padrão
    assert config(pit_ratio=0.4).world_config(1).pit_count == 6  # 0.4 * 15 células
    assert config(pit_count=2).world_config(1).pit_count == 2


def test_mesma_config_da_os_mesmos_resultados():
    first = run_benchmark(config())
    second = run_benchmark(config())
    assert without_times(first) == without_times(second)
    assert {r.seed for r in first} == set(range(20))


def test_todos_os_agentes_jogam_os_mesmos_mundos(fake_agents):
    results = run_benchmark(config(episodes=5, agents=(RANDOM, AgentSpec(ClimbAgent.name))))
    seeds_by_agent = {}
    for r in results:
        seeds_by_agent.setdefault(r.agent, []).append(r.seed)
    assert seeds_by_agent == {"Agente Aleatório": [0, 1, 2, 3, 4], "Sai logo": [0, 1, 2, 3, 4]}

    # a solvabilidade depende só do mundo, então tem que bater entre os agentes
    solvable = {(r.agent, r.seed): r.solvable for r in results}
    assert all(solvable[("Agente Aleatório", s)] == solvable[("Sai logo", s)] for s in range(5))


def test_metricas_de_um_episodio_simples(fake_agents):
    [result] = run_benchmark(config(episodes=1, agents=(AgentSpec(ClimbAgent.name),)))
    assert result.outcome is EpisodeOutcome.LEFT_WITHOUT_GOLD
    assert result.steps == 1
    assert result.score == -1
    assert result.cells_explored == 1
    assert result.arrows_used == 0
    assert result.inferences is None


def test_limite_de_passos_encerra_o_episodio():
    results = run_benchmark(config(max_steps=3))
    assert all(r.steps <= 3 for r in results)
    assert any(r.outcome is EpisodeOutcome.STEP_LIMIT for r in results)


def test_limite_de_tempo_encerra_o_episodio(fake_agents):
    cfg = config(episodes=1, agents=(AgentSpec(SlowAgent.name),), decision_time_limit=0.01)
    [result] = run_benchmark(cfg)
    assert result.outcome is EpisodeOutcome.TIMEOUT
    assert result.steps == 1
    assert result.score == DEATH_PENALTY


def test_deadline_interrompe_multiplas_consultas_dentro_de_um_act(monkeypatch):
    class SlowQueryEngine(LogicalEngine):
        name = "SlowQuery"

        def entails(self, kb, query) -> bool:
            self.check_deadline()
            time.sleep(0.02)
            self.check_deadline()
            return False

    class MultiQueryAgent(ClimbAgent):
        name = "MultiQuery"

        def __init__(self) -> None:
            self.engine = SlowQueryEngine()

        def act(self, percepts: list[Percept]) -> Action:
            for _ in range(25):  # 25 * 0.02s = 0.5s se não interrompesse
                self.engine.entails(None, None)  # type: ignore[arg-type]
            return Action.CLIMB

    builders = dict(agent_registry.AGENT_BUILDERS)
    builders[MultiQueryAgent.name] = lambda spec, seed, _config: MultiQueryAgent()
    monkeypatch.setattr(agent_registry, "AGENT_BUILDERS", builders)

    cfg = config(episodes=1, agents=(AgentSpec(MultiQueryAgent.name),), decision_time_limit=0.05)
    [result] = run_benchmark(cfg)
    assert result.outcome is EpisodeOutcome.TIMEOUT
    assert result.score == DEATH_PENALTY
    assert result.limit_hits is not None and result.limit_hits >= 1
    assert result.max_decision_seconds < 0.25


def test_conta_inferencias_quando_o_agente_tem_motor(fake_agents):
    [result] = run_benchmark(config(episodes=1, agents=(AgentSpec(CountingAgent.name),)))
    assert result.inferences == 15
    assert result.steps == 3


def test_progresso_chega_no_total():
    calls = []
    run_benchmark(config(episodes=4), lambda done, total: calls.append((done, total)))
    assert calls == [(1, 4), (2, 4), (3, 4), (4, 4)]


def test_agente_desconhecido():
    with pytest.raises(ValueError):
        run_benchmark(config(agents=(AgentSpec("Oráculo"),)))


def episode(outcome, score, solvable=True, agent="A", steps=10, mean=0.001):
    return EpisodeResult(
        agent=agent, seed=0, outcome=outcome, solvable=solvable, score=score, steps=steps,
        arrows_used=0, cells_explored=3, inferences=None,
        mean_decision_seconds=mean, max_decision_seconds=mean,
    )


def test_estatisticas_por_agente():
    results = [
        episode(EpisodeOutcome.WIN, 990, solvable=True),
        episode(EpisodeOutcome.FELL_IN_PIT, -1010, solvable=True),
        episode(EpisodeOutcome.EATEN_BY_WUMPUS, -1010, solvable=False),
        episode(EpisodeOutcome.STEP_LIMIT, -500, solvable=False, steps=30, mean=0.002),
    ]
    s = summarize_agent("A", results)
    assert s.episodes == 4 and s.wins == 1
    assert s.win_rate == 0.25
    assert s.mean_score == pytest.approx(-382.5)
    assert s.std_score == pytest.approx(946.06, abs=0.01)  # sqrt(2685075 / 3)
    assert s.pit_death_rate == s.wumpus_death_rate == s.step_limit_rate == 0.25
    assert s.solvable_episodes == 2
    assert s.solvable_win_rate == 0.5
    assert s.unsolvable_win_rate == 0.0
    # (3 * 10 * 0.001 + 30 * 0.002) / 60 decisões
    assert s.mean_decision_seconds == pytest.approx(0.0015)
    assert s.mean_inferences is None


def test_resumo_separa_os_agentes_na_ordem():
    results = [episode(EpisodeOutcome.WIN, 990, agent="B"), episode(EpisodeOutcome.WIN, 990, agent="A")]
    assert [s.agent for s in summarize(results)] == ["B", "A"]
    assert summarize(results)[0].std_score == 0.0
    assert summarize(results)[0].unsolvable_win_rate is None


def test_opcoes_do_agente():
    spec = AgentSpec("Agente Lógico", "dpll", options=(("fallback", "risky"), ("limiar", 0.3)))
    assert spec.option("fallback") == "risky"
    assert spec.option("outra", 1) == 1
    assert spec.label == "Agente Lógico (dpll, fallback=risky, limiar=0.3)"
    assert AgentSpec("Agente Aleatório").label == "Agente Aleatório"


def test_salvar_e_carregar_benchmark(tmp_path):
    cfg = config(episodes=5, pit_ratio=0.3, seeds=(3, 1, 4, 1, 5))
    results = run_benchmark(cfg)
    folder = save_benchmark(cfg, results, root=tmp_path)

    assert {p.name for p in folder.iterdir()} == {"config.json", "episodes.csv", "summary.json"}
    loaded_config, loaded_results = load_benchmark(folder)
    assert loaded_config == cfg
    assert loaded_results == results

    # rodar de novo a config salva dá os mesmos números
    assert without_times(run_benchmark(loaded_config)) == without_times(results)


def test_opcoes_sobrevivem_ao_json(tmp_path, fake_agents):
    spec = AgentSpec(ClimbAgent.name, "dpll", options=(("fallback", "conservative"), ("limiar", 0.25)))
    cfg = config(episodes=1, agents=(spec,))
    folder = save_benchmark(cfg, run_benchmark(cfg), root=tmp_path)
    assert load_benchmark(folder)[0] == cfg


def test_benchmark_com_agente_probabilistico_e_logico():
    cfg = config(
        size=4,
        episodes=3,
        pit_count=5,
        agents=(
            AgentSpec("Agente Lógico", "dpll"),
            AgentSpec("Agente Lógico", "forward_chaining"),
            AgentSpec("Agente Probabilístico", "variable_elimination"),
            AgentSpec("Agente Probabilístico", "enumeration"),
        ),
    )
    prob_agent = agent_registry.build_agent(
        AgentSpec("Agente Probabilístico", "variable_elimination"), 0, cfg
    )
    assert prob_agent._pit_prior == pytest.approx(5 / 15)

    results = run_benchmark(cfg)
    assert len(results) == 12
    assert all(r.inferences is not None for r in results)
    ve_results = [r for r in results if r.agent == "Agente Probabilístico (variable_elimination)"]
    en_results = [r for r in results if r.agent == "Agente Probabilístico (enumeration)"]
    assert [(r.seed, r.outcome, r.score) for r in ve_results] == [
        (r.seed, r.outcome, r.score) for r in en_results
    ]


def test_lista_benchmarks_do_mais_novo_pro_mais_velho(tmp_path):
    cfg = config(episodes=1)
    results = run_benchmark(cfg)
    first = save_benchmark(cfg, results, root=tmp_path)
    second = save_benchmark(cfg, results, root=tmp_path)  # mesmo segundo: ganha sufixo
    assert first != second
    assert set(list_benchmarks(tmp_path)) == {first, second}
    assert list_benchmarks(tmp_path / "nao-existe") == []


def test_from_row_retrocompativel_com_csv_antigo():
    legacy_row = {
        "agent": "Agente Aleatório",
        "seed": "0",
        "outcome": "pit",
        "solvable": "True",
        "score": "-1001",
        "steps": "1",
        "arrows_used": "0",
        "cells_explored": "2",
        "inferences": "",
        "mean_decision_seconds": "0.001",
        "max_decision_seconds": "0.001",
    }
    parsed = EpisodeResult.from_row(legacy_row)
    assert parsed.killed_wumpus is False
    assert parsed.got_gold is False
    assert parsed.queries is None
    assert parsed.engine_seconds is None
    assert parsed.limit_hits is None


def test_compare_pair_e_novas_metricas_de_resumo():
    ep = lambda agent, seed, outcome, score, steps, arrows=0, killed=False, gold=False: EpisodeResult(
        agent=agent,
        seed=seed,
        outcome=outcome,
        solvable=True,
        score=score,
        steps=steps,
        arrows_used=arrows,
        cells_explored=4,
        inferences=20,
        mean_decision_seconds=0.002,
        max_decision_seconds=0.005,
        killed_wumpus=killed,
        got_gold=gold,
        queries=4,
        engine_seconds=0.001,
        limit_hits=0,
    )
    results = [
        ep("A", 0, EpisodeOutcome.WIN, 990, 10, arrows=1, killed=True, gold=True),
        ep("A", 1, EpisodeOutcome.WIN, 980, 20, arrows=0, killed=False, gold=True),
        ep("A", 2, EpisodeOutcome.FELL_IN_PIT, -1005, 5, arrows=1, killed=False, gold=True),
        ep("B", 0, EpisodeOutcome.WIN, 985, 15),
        ep("B", 1, EpisodeOutcome.LEFT_WITHOUT_GOLD, -10, 10),
        ep("B", 2, EpisodeOutcome.EATEN_BY_WUMPUS, -1010, 10),
    ]
    duel = compare_pair(results, "A", "B")
    assert duel.common_seeds == 3
    assert duel.both_won == 1
    assert duel.only_a_won == 1
    assert duel.only_b_won == 0
    assert duel.neither_won == 1
    assert duel.a_higher_score == 3
    assert duel.summary_a.mean_win_steps == pytest.approx(15.0)
    assert duel.summary_a.arrow_accuracy == pytest.approx(0.5)
    assert duel.summary_a.gold_without_win_rate == pytest.approx(1 / 3)
    assert duel.summary_a.median_score == 980.0
    assert duel.summary_a.survival_rate == pytest.approx(2 / 3)
    assert duel.notable_seeds[0].seed == 1


def test_run_benchmark_cancelamento_e_metadata(tmp_path):
    cfg = config(episodes=10)
    count = 0

    def cancel_after_three() -> bool:
        return count >= 3

    def track(done: int, _total: int) -> None:
        nonlocal count
        count = done

    partial = run_benchmark(cfg, on_progress=track, is_cancelled=cancel_after_three)
    assert len(partial) == 3

    folder = save_benchmark(config(episodes=2), run_benchmark(config(episodes=2)), root=tmp_path)
    meta = load_benchmark_metadata(folder)
    assert meta.folder == folder
    assert meta.config.episodes == 2
