"""Contratos de estado trafegados entre as telas e widgets da GUI."""

from dataclasses import dataclass
from enum import Enum

from src.core.config import WorldConfig
from src.core.environment import Outcome
from src.core.models import Direction


class ActuatorType(Enum):
    """Quem controla o agente durante a partida."""

    HUMAN = "human"
    AGENT_RANDOM = "random"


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
