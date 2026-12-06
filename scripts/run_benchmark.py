"""Roda um benchmark pelo terminal e salva em data/benchmarks/.

Uso (na raiz do projeto):
    python -m scripts.run_benchmark
    python -m scripts.run_benchmark --size 6 --episodes 100 --agent "Agente Aleatório"
    python -m scripts.run_benchmark --agent "Agente Lógico:dpll" --agent "Agente Lógico:resolution"

O agente é passado como "nome" ou "nome:motor". Os nomes disponíveis
estão em src/simulation/agents.py.
"""

import argparse

from src.simulation.agents import AGENT_BUILDERS
from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig
from src.simulation.runner import run_benchmark
from src.simulation.stats import summarize
from src.simulation.storage import save_benchmark


def parse_agent(text: str) -> AgentSpec:
    name, _, engine = text.partition(":")
    return AgentSpec(name.strip(), engine.strip() or None)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark do Mundo de Wumpus")
    parser.add_argument("--size", type=int, default=4)
    parser.add_argument("--episodes", type=int, default=100)
    parser.add_argument("--first-seed", type=int, default=0)
    parser.add_argument("--pits", type=int, default=None, help="quantidade fixa de poços")
    parser.add_argument("--pit-ratio", type=float, default=None, help="proporção de poços")
    parser.add_argument("--wumpus-every", type=int, default=1, help="o Wumpus anda a cada k turnos")
    parser.add_argument("--max-steps", type=int, default=500)
    parser.add_argument("--time-limit", type=float, default=5.0, help="segundos por decisão")
    parser.add_argument(
        "--agent", action="append", type=parse_agent,
        help=f"pode repetir. Opções: {', '.join(AGENT_BUILDERS)}",
    )
    parser.add_argument("--no-save", action="store_true", help="só mostra, não grava")
    args = parser.parse_args()

    config = BenchmarkConfig(
        size=args.size,
        episodes=args.episodes,
        agents=tuple(args.agent or [AgentSpec(next(iter(AGENT_BUILDERS)))]),
        pit_count=args.pits,
        pit_ratio=args.pit_ratio,
        first_seed=args.first_seed,
        wumpus_move_every=args.wumpus_every,
        max_steps=args.max_steps,
        decision_time_limit=args.time_limit,
    )

    def progress(done: int, total: int) -> None:
        print(f"\r{done}/{total} episódios", end="", flush=True)

    results = run_benchmark(config, progress)
    print()

    for item in summarize(results):
        print(
            f"{item.agent}: vitórias {item.win_rate:.0%} | "
            f"pontuação {item.mean_score:.1f} ± {item.std_score:.1f} | "
            f"poço {item.pit_death_rate:.0%} | Wumpus {item.wumpus_death_rate:.0%} | "
            f"limite de passos {item.step_limit_rate:.0%} | "
            f"{item.mean_decision_seconds * 1000:.3f} ms/decisão"
        )

    if not args.no_save:
        print(f"salvo em {save_benchmark(config, results)}")


if __name__ == "__main__":
    main()
