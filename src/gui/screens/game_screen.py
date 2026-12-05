
"""Tela de execução da partida: modos humano e agente, RichLog, seed e modo claro (Tasks 2.4–2.7)."""

from collections.abc import Mapping

from rich.markup import escape
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.screen import Screen
from textual.timer import Timer
from textual.widgets import Button, Footer, Header, Label, RichLog

from src.agents.agent_base import Agent
from src.agents.logical_agent import LogicalAgent
from src.agents.probabilistic_agent import ProbabilisticAgent
from src.core.environment import TURN_ORDER, WumpusEnvironment
from src.core.generator import START
from src.core.models import Action, Direction, Percept, Position
from src.gui.screens.result_screen import OUTCOME_TITLES
from src.gui.state import (
    ACTUATOR_LABELS,
    ActuatorType,
    GameResult,
    GameSessionConfig,
    build_agent,
)
from src.gui.widgets.status_panel import DIRECTION_LABELS, StatusPanel
from src.gui.widgets.world_grid import WorldGridWidget

_MIN_STEP_DELAY = 0.05
_MAX_STEP_DELAY = 3.0

ACTION_LABELS: dict[Action, str] = {
    Action.FORWARD: "Andar para frente",
    Action.TURN_LEFT: "Girar à esquerda",
    Action.TURN_RIGHT: "Girar à direita",
    Action.GRAB: "Pegar ouro",
    Action.SHOOT: "Atirar flecha",
    Action.CLIMB: "Sair da caverna",
}

PERCEPT_RICH: dict[Percept, str] = {
    Percept.BREEZE: "[bright_blue]Brisa (~)[/]",
    Percept.STENCH: "[yellow]Fedor (!)[/]",
    Percept.GLITTER: "[bold yellow]Brilho (★)[/]",
    Percept.SCREAM: "[bold green]Grito (Wumpus morto!)[/]",
    Percept.WUMPUS_MOVED: "[magenta]Wumpus se moveu[/]",
}


def turn_actions(current: Direction, target: Direction) -> list[Action]:
    """Calcula a menor sequência de giros de current até target."""
    diff = (TURN_ORDER.index(target) - TURN_ORDER.index(current)) % 4

    if diff == 0:
        return []

    if diff == 1:
        return [Action.TURN_RIGHT]

    if diff == 2:
        return [Action.TURN_RIGHT, Action.TURN_RIGHT]

    return [Action.TURN_LEFT]


class GameScreen(Screen[None]):
    """Tela principal da partida com grade, painel lateral e RichLog."""

    BINDINGS = [
        Binding("w", "face_north", "Mirar N", priority=True),
        Binding("d", "face_east", "Mirar L", priority=True),
        Binding("s", "face_south", "Mirar S", priority=True),
        Binding("a", "face_west", "Mirar O", priority=True),
        Binding("up", "move_north", "Ir N", priority=True),
        Binding("right", "move_east", "Ir L", priority=True),
        Binding("down", "move_south", "Ir S", priority=True),
        Binding("left", "move_west", "Ir O", priority=True),
        Binding("f", "shoot", "Atirar", priority=True),
        Binding("e", "grab", "Pegar", priority=True),
        Binding("g", "climb", "Sair", priority=True),
        Binding("l", "toggle_light_mode", "Modo claro", priority=True),
        Binding("space", "agent_step_or_toggle", "Passo / Pausar", priority=True),
        Binding("plus", "speed_faster", "Mais rápido", show=False, priority=True),
        Binding("equals_sign", "speed_faster", "Mais rápido", show=False, priority=True),
        Binding("minus", "speed_slower", "Mais lento", show=False, priority=True),
    ]

    DEFAULT_CSS = """
    GameScreen {
        layout: vertical;
    }

    #game-layout {
        height: 1fr;
        padding: 1;
    }

    #board-column {
        width: 1fr;
        height: 1fr;
        margin-right: 1;
        border: round $primary;
        background: $surface-darken-1;
        padding: 0 1;
    }

    #board-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        color: $accent;
        margin-top: 1;
    }

    #grid-scroll {
        width: 1fr;
        height: 1fr;
        align: center middle;
    }

    #side-column {
        width: 48;
        min-width: 36;
        height: 1fr;
    }

    #log-title {
        text-style: bold;
        color: $accent;
        margin-bottom: 0;
    }

    #event-log {
        height: 1fr;
        border: round $primary;
        background: $surface;
        margin-bottom: 1;
    }

    #finish-game {
        width: 100%;
    }
    """

    def __init__(self, session: GameSessionConfig) -> None:
        super().__init__()

        self._session = session
        self._env = WumpusEnvironment()
        self._env.reset(session.world)

        self._agent: Agent | None = build_agent(session)

        if self._agent is not None:
            self._agent.reset(session.world.size)

            if isinstance(self._agent, ProbabilisticAgent):
                self._agent.observe(self._env.percepts())
        self._step_delay: float | None = session.step_delay
        self._auto_running: bool = False
        self._auto_timer: Timer | None = None

        self._visited: set[Position] = {START}
        self._known_percepts: dict[Position, set[Percept]] = {
            START: set(self._env.percepts()),
        }

        self._light_mode: bool = session.light_mode
        self._heatmap_colors: dict[Position, str] | None = None
        self._pit_risks: dict[Position, float] | None = None
        self._finished: bool = False

    @property
    def session(self) -> GameSessionConfig:
        return self._session

    @property
    def env(self) -> WumpusEnvironment:
        return self._env

    @property
    def light_mode(self) -> bool:
        return self._light_mode

    @property
    def is_agent_mode(self) -> bool:
        return self._agent is not None

    @property
    def auto_running(self) -> bool:
        return self._auto_running

    @property
    def step_delay(self) -> float | None:
        return self._step_delay

    @property
    def heatmap_enabled(self) -> bool:
        """O heatmap de risco de poço só existe para o agente probabilístico."""
        return isinstance(self._agent, ProbabilisticAgent)

    def compose(self) -> ComposeResult:
        actuator_label = ACTUATOR_LABELS[self._session.actuator]

        yield Header()

        with Horizontal(id="game-layout"):
            with Vertical(id="board-column"):
                yield Label("Jogo", id="board-title", classes="stage-title")

                with ScrollableContainer(id="grid-scroll"):
                    yield WorldGridWidget(
                        self._session.world.size,
                        id="world-grid",
                    )

            with Vertical(id="side-column"):
                yield StatusPanel(
                    self._session.world.seed,
                    actuator_label=actuator_label,
                    is_agent=self.is_agent_mode,
                    id="status-panel",
                )

                yield Label(
                    "Log de Percepções e Ações",
                    id="log-title",
                )

                yield RichLog(
                    id="event-log",
                    markup=True,
                    wrap=True,
                    highlight=False,
                )

                yield Button(
                    "Encerrar partida",
                    id="finish-game",
                    variant="warning",
                )

        yield Footer()

    def on_mount(self) -> None:
        log = self.query_one("#event-log", RichLog)
        world = self._session.world

        log.write(
            f"[bold cyan]Partida iniciada[/] · Grade {world.size}x{world.size} "
            f"· Poços: {world.resolved_pit_count()} · Seed: [bold]{world.seed}[/]"
        )

        if self._agent is not None:
            if self._step_delay is not None:
                self._start_auto_timer()

                log.write(
                    f"[bold green]{self._agent.name}[/] · Modo automático "
                    f"({self._step_delay:.2f}s/passo) · "
                    f"[dim]Espaço pausa/retoma[/]"
                )
            else:
                log.write(
                    f"[bold green]{self._agent.name}[/] · Modo passo a passo "
                    f"· [dim]Pressione Espaço para avançar[/]"
                )

        if isinstance(self._agent, LogicalAgent):
            log.write(
                f"[dim]Motor lógico: {self._session.logical_engine} · "
                f"Fallback: {self._session.logical_fallback}[/]"
            )

        if self.heatmap_enabled:
            log.write(
                "[bold]Heatmap de risco de poço ligado:[/] "
                "[green]verde[/] = seguro, "
                "[yellow]âmbar[/] = incerto, "
                "[red]vermelho[/] = provável poço"
            )

        log.write(
            f"[dim]Início (0, 0)[/] → "
            f"{self._format_percepts(self._env.percepts())}"
        )

        self._update_heatmap()
        self._refresh_ui()

    def on_unmount(self) -> None:
        self._stop_auto_timer()

    def _update_heatmap(self) -> None:
        """Recalcula o heatmap a partir da crença do agente probabilístico."""
        if isinstance(self._agent, ProbabilisticAgent):
            self.apply_heatmap(self._agent.risk_map())

    def _pit_prior(self) -> float | None:
        if not self.heatmap_enabled:
            return None

        world = self._session.world
        return world.resolved_pit_count() / world.free_cells()

    def apply_heatmap(
        self,
        risks: Mapping[Position, float] | None,
    ) -> None:
        """Atualiza o heatmap dinâmico da grade."""
        grid = self.query_one("#world-grid", WorldGridWidget)

        if risks is None:
            self._heatmap_colors = None
            self._pit_risks = None
            grid.apply_heatmap(None)
            return

        from src.gui.widgets.world_grid import risk_to_color

        self._pit_risks = dict(risks)

        self._heatmap_colors = {
            pos: risk_to_color(risk)
            for pos, risk in risks.items()
        }

        grid.apply_heatmap(risks)

    # ---- controles do modo humano ----

    def action_face_north(self) -> None:
        self._face_direction(Direction.NORTH)

    def action_face_east(self) -> None:
        self._face_direction(Direction.EAST)

    def action_face_south(self) -> None:
        self._face_direction(Direction.SOUTH)

    def action_face_west(self) -> None:
        self._face_direction(Direction.WEST)

    def action_move_north(self) -> None:
        self._move_in_direction(Direction.NORTH)

    def action_move_east(self) -> None:
        self._move_in_direction(Direction.EAST)

    def action_move_south(self) -> None:
        self._move_in_direction(Direction.SOUTH)

    def action_move_west(self) -> None:
        self._move_in_direction(Direction.WEST)

    def action_shoot(self) -> None:
        if not self._can_human_act():
            return

        if self._env.arrows_left() == 0:
            self.query_one("#event-log", RichLog).write(
                "[dim]Você não tem mais flechas.[/]"
            )
            return

        self._execute_actions([Action.SHOOT])

    def action_grab(self) -> None:
        if not self._can_human_act():
            return

        self._execute_actions([Action.GRAB])

    def action_climb(self) -> None:
        if not self._can_human_act():
            return

        self._execute_actions([Action.CLIMB])

    def action_toggle_light_mode(self) -> None:
        self._light_mode = not self._light_mode
        self._refresh_ui()

        log = self.query_one("#event-log", RichLog)

        estado = (
            "LIGADO (mapa revelado)"
            if self._light_mode
            else "DESLIGADO (às cegas)"
        )

        log.write(f"[bold magenta]Modo claro:[/] {estado}")

    # ---- controles do modo agente ----

    def action_agent_step_or_toggle(self) -> None:
        if isinstance(self.focused, Button):
            self.focused.press()
            return

        if self._agent is None or self._finished or self._env.is_over():
            return

        if self._step_delay is None:
            self._agent_step()
            return

        log = self.query_one("#event-log", RichLog)

        if self._auto_running:
            self._stop_auto_timer()
            log.write("[yellow]Execução automática pausada.[/]")
        else:
            self._start_auto_timer()
            log.write(
                f"[green]Execução automática retomada "
                f"({self._step_delay:.2f}s/passo).[/]"
            )

        self._refresh_ui()

    def action_speed_faster(self) -> None:
        if (
            self._agent is None
            or self._finished
            or self._step_delay is None
        ):
        if self._agent is None or self._finished or self._env.is_over() or self._step_delay is None:
            return

        self._step_delay = max(
            _MIN_STEP_DELAY,
            round(self._step_delay * 0.75, 2),
        )

        if self._auto_running:
            self._start_auto_timer()

        self.query_one("#event-log", RichLog).write(
            f"[dim]Velocidade ajustada: "
            f"{self._step_delay:.2f}s/passo[/]"
        )

        self._refresh_ui()

    def action_speed_slower(self) -> None:
        if (
            self._agent is None
            or self._finished
            or self._step_delay is None
        ):
        if self._agent is None or self._finished or self._env.is_over() or self._step_delay is None:
            return

        self._step_delay = min(
            _MAX_STEP_DELAY,
            round(self._step_delay * 1.25, 2),
        )

        if self._auto_running:
            self._start_auto_timer()

        self.query_one("#event-log", RichLog).write(
            f"[dim]Velocidade ajustada: "
            f"{self._step_delay:.2f}s/passo[/]"
        )

        self._refresh_ui()

    def _start_auto_timer(self) -> None:
        self._stop_auto_timer()

        if (
            self._step_delay is None
            or self._finished
            or self._env.is_over()
        ):
            return

        self._auto_running = True

        self._auto_timer = self.set_interval(
            self._step_delay,
            self._agent_step,
        )

    def _stop_auto_timer(self) -> None:
        if self._auto_timer is not None:
            self._auto_timer.stop()
            self._auto_timer = None

        self._auto_running = False

    def _agent_step(self) -> None:
        if (
            self._agent is None
            or self._finished
            or self._env.is_over()
        ):
            self._stop_auto_timer()
            return

        percepts = self._env.percepts()
        action = self._agent.act(percepts)

        if isinstance(self._agent, ProbabilisticAgent):
            self._update_heatmap()

        if isinstance(self._agent, (ProbabilisticAgent, LogicalAgent)):
            explanation = escape(self._agent.explanation)

            if explanation:
                self.query_one("#event-log", RichLog).write(
                    f"[dim]↳ {explanation}[/]"
                )

        self._execute_actions([action])

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "copy-seed":
            seed_str = str(self._session.world.seed)
            self.app.copy_to_clipboard(seed_str)
            self.app.notify(f"Seed {seed_str} copiada!")

        elif event.button.id == "finish-game":
            self._finish_game()

    # ---- execução de ações e atualização visual ----

    def _can_human_act(self) -> bool:
        return (
            not self._finished
            and not self._env.is_over()
            and self._session.actuator is ActuatorType.HUMAN
        )

    def _face_direction(self, target: Direction) -> None:
        if not self._can_human_act():
            return

        actions = turn_actions(self._env.direction(), target)

        if not actions:
            return

        self._execute_actions(actions)

    def _move_in_direction(self, target: Direction) -> None:
        if not self._can_human_act():
            return

        actions = (
            turn_actions(self._env.direction(), target)
            + [Action.FORWARD]
        )

        self._execute_actions(actions)

    def _execute_actions(self, actions: list[Action]) -> None:
        log = self.query_one("#event-log", RichLog)

        for action in actions:
            if self._env.is_over():
                break

            percepts = self._env.step(action)
            pos = self._env.agent_position()

            self._visited.add(pos)

            if Percept.WUMPUS_MOVED in percepts:
                for recorded in self._known_percepts.values():
                    recorded.discard(Percept.STENCH)

            if Percept.SCREAM in percepts:
                for recorded in self._known_percepts.values():
                    recorded.discard(Percept.STENCH)

            self._known_percepts[pos] = {
                p
                for p in percepts
                if p in (Percept.BREEZE, Percept.STENCH)
            }

            direction_label = DIRECTION_LABELS[
                self._env.direction()
            ]

            percept_summary = self._format_percepts(percepts)

            log.write(
                f"[bold cyan]T{self._env.turns()}[/] · "
                f"{ACTION_LABELS[action]} "
                f"@ ({pos.x},{pos.y}) {direction_label} "
                f"→ {percept_summary}"
            )

            self._refresh_ui()

            if self._env.is_over():
                self._handle_game_over()
                return

    def _format_percepts(self, percepts: list[Percept]) -> str:
        if not percepts:
            return "[dim]Sem percepções[/]"

        return ", ".join(
            PERCEPT_RICH[percept]
            for percept in percepts
        )

    def _execution_label(self) -> str | None:
        if self._agent is None:
            return None

        if self._env.is_over():
            return "Encerrada"
        if self._step_delay is None:
            return "Passo a passo (Espaço)"

        if self._auto_running:
            return f"Automático ({self._step_delay:.2f}s)"

        return f"Pausado ({self._step_delay:.2f}s)"

    def _refresh_ui(self) -> None:
        pit_prior = self._pit_prior()

        grid = self.query_one(
            "#world-grid",
            WorldGridWidget,
        )

        grid.refresh_from_env(
            self._env,
            self._visited,
            self._known_percepts,
            light_mode=self._light_mode,
            heatmap_colors=self._heatmap_colors,
            pit_risks=self._pit_risks,
            pit_prior=pit_prior,
        )

        status = self.query_one(
            "#status-panel",
            StatusPanel,
        )

        status.refresh_status(
            self._env,
            light_mode=self._light_mode,
            visited_count=len(self._visited),
            execution_label=self._execution_label(),
            pit_prior=pit_prior,
        )

    def _handle_game_over(self) -> None:
        """Mantém o estado final visível na GameScreen até o usuário abrir o resultado."""
        self._stop_auto_timer()
        outcome_title = OUTCOME_TITLES[self._env.outcome()]
        self.query_one("#event-log", RichLog).write(
            f"[bold yellow]Partida encerrada:[/] {escape(outcome_title)} "
            f'· [dim]Clique em "Ver resultado" para continuar[/]'
        )
        finish_button = self.query_one("#finish-game", Button)
        finish_button.label = "Ver resultado"
        finish_button.variant = "success"
        finish_button.focus()
        self._refresh_ui()

    def _finish_game(self) -> None:
        if self._finished:
            return

        self._stop_auto_timer()
        self._finished = True

        result = GameResult(
            session=self._session,
            outcome=self._env.outcome(),
            score=self._env.score(),
            turns=self._env.turns(),
            visited_count=len(self._visited),
            arrows_used=1 - self._env.arrows_left(),
            has_gold=self._env.has_gold(),
        )

        self.app.show_result(result)  # type: ignore[attr-defined]