"""Lista de seeds do benchmark (tarefa 7.A.2).

A lista é gerada uma vez só e todos os agentes jogam exatamente esses
mundos, senão a comparação não é justa.
"""

from src.simulation.benchmark_config import BenchmarkConfig


def benchmark_seeds(config: BenchmarkConfig) -> tuple[int, ...]:
    if config.seeds is not None:
        return tuple(config.seeds)
    return tuple(range(config.first_seed, config.first_seed + config.episodes))
