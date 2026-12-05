"""Contratos de estado trafegados entre as telas e widgets da GUI."""

from dataclasses import dataclass
from enum import Enum

from src.agents.agent_base import Agent
from src.agents.probabilistic_agent import DEFAULT_RISK_THRESHOLD, ProbabilisticAgent
from src.agents.random_agent import RandomAgent
from src.core.config import WorldConfig
from src.core.environment import Outcome
from src.core.models import Direction
from src.inference.probabilistic import DEFAULT_PROBABILISTIC_ENGINE, create_probabilistic_engine


class ActuatorType(Enum):
    """Quem controla o agente durante a partida."""

    HUMAN = "human"
    AGENT_RANDOM = "random"
    AGENT_PROBABILISTIC = "probabilistic"


ACTUATOR_LABELS: dict[ActuatorType, str] = {
    ActuatorType.HUMAN: "Humano (teclado)",
    ActuatorType.AGENT_RANDOM: "Agente Aleatório",
    ActuatorType.AGENT_PROBABILISTIC: "Agente Probabilístico",
}


def build_agent(session: "GameSessionConfig") -> Agent | None:
    """Instancia o agente configurado na sessão, ou None no modo humano."""
    if session.actuator is ActuatorType.HUMAN:
        return None
    if session.actuator is ActuatorType.AGENT_RANDOM:
        return RandomAgent(seed=session.world.seed)
    if session.actuator is ActuatorType.AGENT_PROBABILISTIC:
        world = session.world
        # O prior do agente é a densidade real de poços do mundo configurado.
        return ProbabilisticAgent(
            create_probabilistic_engine(session.prob_engine),
            risk_threshold=session.risk_threshold,
            pit_prior=world.resolved_pit_count() / world.free_cells(),
        )
    raise ValueError(f"Atuador não suportado: {session.actuator}")


class PitMode(Enum):
    """Modo de definição de poços na tela de configuração."""

    RATIO = "ratio"
    COUNT = "count"


@dataclass(frozen=True)
class GameSessionConfig:
    """Configuração completa de uma sessão de jogo na GUI."""

    world: WorldConfig
    actuator: ActuatorType = ActuatorType.HUMAN
    pit_mode: PitMode = PitMode.RATIO
    pit_ratio: float | None = None
    step_delay: float | None = None  # None = passo a passo (usado na Etapa 2)
    light_mode: bool = False
    prob_engine: str = DEFAULT_PROBABILISTIC_ENGINE  # id do motor do agente probabilístico
    risk_threshold: float = DEFAULT_RISK_THRESHOLD  # risco máximo aceito pelo agente probabilístico


@dataclass(frozen=True)
class GameResult:
    """Resumo final de uma partida exibido na ResultScreen."""

    session: GameSessionConfig
    outcome: Outcome | None
    score: int
    turns: int
    visited_count: int
    arrows_used: int
    has_gold: bool


@dataclass(frozen=True)
class CellViewState:
    """Estado visual de uma célula na grade."""

    visited: bool = False
    is_agent: bool = False
    agent_direction: Direction | None = None
    has_pit: bool = False
    has_wumpus: bool = False
    has_gold: bool = False
    has_breeze: bool = False
    has_stench: bool = False
    is_start: bool = False
    light_mode: bool = False
    heatmap_color: str | None = None
    pit_probability: float | None = None
    pit_is_prior: bool = False
