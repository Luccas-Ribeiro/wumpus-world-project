"""Painel lateral de status, percepções atuais, seed e legenda."""

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Label, Static

from src.core.environment import WumpusEnvironment
from src.core.models import Direction, Percept

DIRECTION_LABELS: dict[Direction, str] = {
    Direction.NORTH: "Norte (▲)",
    Direction.EAST: "Leste (▶)",
    Direction.SOUTH: "Sul (▼)",
    Direction.WEST: "Oeste (◀)",
}

PERCEPT_LABELS: dict[Percept, str] = {
    Percept.BREEZE: "Brisa (~)",
    Percept.STENCH: "Fedor (!)",
    Percept.GLITTER: "Brilho (★)",
    Percept.SCREAM: "Grito",
    Percept.WUMPUS_MOVED: "Wumpus moveu",
}


class StatusPanel(Vertical):
    """Exibe métricas da partida, percepções atuais, seed e legenda."""

    DEFAULT_CSS = """
    StatusPanel {
        height: auto;
        padding: 1;
        border: round $primary;
        background: $surface;
        margin-bottom: 1;
    }

    StatusPanel .status-heading {
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }

    StatusPanel .seed-row {
        height: auto;
        align: left middle;
        margin-bottom: 1;
    }

    StatusPanel #seed-label {
        width: 1fr;
    }

    StatusPanel #copy-seed {
        min-width: 12;
        height: 1;
        border: none;
    }

    StatusPanel .status-line {
        height: auto;
    }

    StatusPanel .legend {
        margin-top: 1;
        color: $text-muted;
    }
    """

    def __init__(
        self,
        seed: int,
        *,
        actuator_label: str = "Humano (teclado)",
        is_agent: bool = False,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._seed = seed
        self._actuator_label = actuator_label
        self._is_agent = is_agent

    def compose(self) -> ComposeResult:
        controls_hint = (
            "Controles: Espaço passo/pausar · +/- velocidade · L modo claro"
            if self._is_agent
            else "Controles: WASD mirar · Setas mover · F atirar · E pegar · G sair · L modo claro"
        )
        yield Label("Status da Partida", classes="status-heading")
        with Horizontal(classes="seed-row"):
            yield Label(f"Seed: {self._seed}", id="seed-label")
            yield Button("Copiar seed", id="copy-seed", variant="default")
        yield Static("", id="metrics-summary", classes="status-line")
        yield Static("", id="percepts-summary", classes="status-line")
        yield Static(
            "Legenda: ▲▶▼◀ Agente · W Wumpus · P Poço · ★ Ouro · S Início · ~ Brisa · ! Fedor\n"
            f"{controls_hint}",
            id="controls-legend",
            classes="legend",
        )

    def refresh_status(
        self,
        env: WumpusEnvironment,
        *,
        light_mode: bool,
        visited_count: int,
        execution_label: str | None = None,
        pit_prior: float | None = None,
    ) -> None:
        pos = env.agent_position()
        direction = DIRECTION_LABELS[env.direction()]
        gold_str = "Sim" if env.has_gold() else "Não"
        mode_str = "Claro (revelado)" if light_mode else "Escuro (às cegas)"
        exec_line = f"  |  Execução: {execution_label}" if execution_label else ""
        prior_line = f"  |  Prior poço: {pit_prior:.0%}" if pit_prior is not None else ""

        metrics = (
            f"Atuador: {self._actuator_label}{exec_line}\n"
            f"Pontuação: {env.score()}  |  Turno: {env.turns()}\n"
            f"Posição: ({pos.x}, {pos.y})  |  Direção: {direction}\n"
            f"Flecha: {env.arrows_left()}  |  Ouro: {gold_str}  |  Visitadas: {visited_count}\n"
            f"Visualização: {mode_str}{prior_line}"
        )
        self.query_one("#metrics-summary", Static).update(metrics)

        percepts = env.percepts()
        if percepts:
            percept_text = ", ".join(PERCEPT_LABELS[p] for p in percepts)
        else:
            percept_text = "Nenhuma"
        self.query_one("#percepts-summary", Static).update(f"Percepções: {percept_text}")
