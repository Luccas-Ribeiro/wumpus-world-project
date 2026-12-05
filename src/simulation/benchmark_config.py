"""Configuração do benchmark (tarefa 7.A.1).

É o "contrato" entre a GUI e o simulation: a tela de benchmark só precisa
montar um BenchmarkConfig e mandar rodar, sem saber como os episódios são
executados.
"""

import math
from dataclasses import dataclass

from src.core.config import DEFAULT_PIT_RATIO, MAX_SIZE, MIN_SIZE, WorldConfig


type OptionValue = str | int | float | bool


@dataclass(frozen=True)
class AgentSpec:
    """Um agente pra comparar, com o motor quando ele usar um (ex.: DPLL).

    `options` guarda parâmetros de cada agente, tipo a política de fallback
    do lógico ou o limiar de risco do probabilístico. Fica como tupla de
    pares pra config continuar imutável:

        AgentSpec("Agente Lógico", "DPLL", options=(("fallback", "arriscar"),))
    """

    agent: str
    engine: str | None = None
    options: tuple[tuple[str, OptionValue], ...] = ()

    def option(self, name: str, default: OptionValue | None = None) -> OptionValue | None:
        return dict(self.options).get(name, default)

    @property
    def label(self) -> str:
        details = [self.engine] if self.engine else []
        details += [f"{name}={value}" for name, value in self.options]
        return f"{self.agent} ({', '.join(details)})" if details else self.agent


@dataclass(frozen=True)
class BenchmarkConfig:
    """Tudo que precisa pra repetir um benchmark do mesmo jeito.

    Os poços seguem a mesma ideia da tela de configuração: pit_count fixo ou
    pit_ratio (proporção das células livres). Sem nenhum dos dois, usa a
    proporção padrão.

    Se `seeds` não for passado, usamos first_seed, first_seed + 1, ...,
    até completar `episodes`.
    """

    size: int
    episodes: int
    agents: tuple[AgentSpec, ...]
    pit_count: int | None = None
    pit_ratio: float | None = None
    seeds: tuple[int, ...] | None = None
    first_seed: int = 0
    wumpus_move_every: int = 1
    max_steps: int = 500                 # passou disso, o episódio termina como "step_limit"
    decision_time_limit: float | None = 5.0  # segundos por decisão; None = sem limite

    def __post_init__(self) -> None:
        if not MIN_SIZE <= self.size <= MAX_SIZE:
            raise ValueError(f"size deve estar entre {MIN_SIZE} e {MAX_SIZE}")
        if self.episodes < 1:
            raise ValueError("precisa de pelo menos 1 episódio")
        if not self.agents:
            raise ValueError("escolha pelo menos um agente")
        labels = [spec.label for spec in self.agents]
        if len(set(labels)) != len(labels):
            raise ValueError("não repita agentes com a mesma configuração no benchmark")
        if self.pit_count is not None and self.pit_ratio is not None:
            raise ValueError("use pit_count ou pit_ratio, não os dois")
        if self.pit_ratio is not None and not 0.0 <= self.pit_ratio <= 1.0:
            raise ValueError("pit_ratio deve estar entre 0 e 1")
        if self.seeds is not None and len(self.seeds) != self.episodes:
            raise ValueError("a lista de seeds tem que ter um seed por episódio")
        if self.max_steps < 1:
            raise ValueError("max_steps deve ser pelo menos 1")
        if self.decision_time_limit is not None and (
            not math.isfinite(self.decision_time_limit) or self.decision_time_limit <= 0
        ):
            raise ValueError("decision_time_limit deve ser um número finito positivo")
        # já valida tamanho/poços/k criando um mundo de teste
        self.world_config(0)

    def resolved_pit_count(self) -> int | None:
        if self.pit_ratio is None or abs(self.pit_ratio - DEFAULT_PIT_RATIO) < 1e-9:
            return self.pit_count
        return round(self.pit_ratio * (self.size * self.size - 1))

    def world_config(self, seed: int) -> WorldConfig:
        """Mundo de um episódio. Todos os agentes recebem o mesmo mundo pro mesmo seed."""
        return WorldConfig(
            size=self.size,
            seed=seed,
            pit_count=self.resolved_pit_count(),
            wumpus_move_every=self.wumpus_move_every,
        )
