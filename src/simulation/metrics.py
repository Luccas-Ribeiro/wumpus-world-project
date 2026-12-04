"""Métricas de cada episódio (tarefa 7.A.4)."""

from dataclasses import dataclass, fields
from enum import Enum

from src.core.environment import Outcome


class EpisodeOutcome(Enum):
    """Como o episódio acabou. Os 4 primeiros vêm do ambiente."""

    WIN = "win"
    FELL_IN_PIT = "pit"
    EATEN_BY_WUMPUS = "wumpus"
    LEFT_WITHOUT_GOLD = "left_without_gold"
    STEP_LIMIT = "step_limit"  # chegou no max_steps sem terminar
    TIMEOUT = "timeout"        # uma decisão passou do limite de tempo

    @classmethod
    def from_environment(cls, outcome: Outcome) -> "EpisodeOutcome":
        return cls(outcome.value)


@dataclass(frozen=True)
class EpisodeResult:
    agent: str               # label do AgentSpec, ex.: "Agente Lógico (DPLL)"
    seed: int
    outcome: EpisodeOutcome
    solvable: bool           # tinha caminho seguro até o ouro no começo (has_safe_path)
    score: int
    steps: int
    arrows_used: int
    cells_explored: int      # células diferentes que o agente pisou
    inferences: int | None   # None quando o agente não expõe um motor
    mean_decision_seconds: float
    max_decision_seconds: float

    @property
    def won(self) -> bool:
        return self.outcome is EpisodeOutcome.WIN

    def to_row(self) -> dict[str, object]:
        """Linha pro CSV."""
        row = {field.name: getattr(self, field.name) for field in fields(self)}
        row["outcome"] = self.outcome.value
        return row

    @classmethod
    def from_row(cls, row: dict[str, str]) -> "EpisodeResult":
        """Lê de volta uma linha do CSV (tudo chega como texto)."""
        return cls(
            agent=row["agent"],
            seed=int(row["seed"]),
            outcome=EpisodeOutcome(row["outcome"]),
            solvable=row["solvable"] == "True",
            score=int(row["score"]),
            steps=int(row["steps"]),
            arrows_used=int(row["arrows_used"]),
            cells_explored=int(row["cells_explored"]),
            inferences=int(row["inferences"]) if row["inferences"] else None,
            mean_decision_seconds=float(row["mean_decision_seconds"]),
            max_decision_seconds=float(row["max_decision_seconds"]),
        )
