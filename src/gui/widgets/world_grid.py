"""Widget da grade do Mundo de Wumpus com suporte a cor de fundo dinâmica (heatmap)."""

from collections.abc import Mapping

from rich.text import Text
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from src.core.environment import WumpusEnvironment
from src.core.generator import START
from src.core.models import Direction, Percept, Position
from src.core.percepts import percepts_at
from src.gui.state import CellViewState

CELL_WIDTH = 7
CELL_HEIGHT = 4

DIRECTION_SYMBOL: dict[Direction, str] = {
    Direction.NORTH: "▲",
    Direction.EAST: "▶",
    Direction.SOUTH: "▼",
    Direction.WEST: "◀",
}

_HEATMAP_STOPS: tuple[tuple[float, tuple[int, int, int]], ...] = (
    (0.00, (27, 67, 50)),    # verde escuro seguro (#1b4332)
    (0.25, (74, 107, 34)),   # oliva risco baixo (#4a6b22)
    (0.50, (127, 96, 0)),    # âmbar atenção (#7f6000)
    (0.75, (158, 66, 20)),   # laranja-ferrugem risco alto (#9e4214)
    (1.00, (139, 30, 30)),   # vermelho perigo (#8b1e1e)
)
UNEXPLORED_PRIOR_COLOR = "#23272e"


def risk_to_color(risk: float) -> str:
    """Converte uma probabilidade de risco em [0.0, 1.0] para uma cor hex #RRGGBB."""
    clamped = max(0.0, min(1.0, float(risk)))
    for (p0, start), (p1, end) in zip(_HEATMAP_STOPS, _HEATMAP_STOPS[1:]):
        if clamped <= p1:
            t = (clamped - p0) / (p1 - p0)
            r = round(start[0] + (end[0] - start[0]) * t)
            g = round(start[1] + (end[1] - start[1]) * t)
            b = round(start[2] + (end[2] - start[2]) * t)
            return f"#{r:02x}{g:02x}{b:02x}"
    r, g, b = _HEATMAP_STOPS[-1][1]
    return f"#{r:02x}{g:02x}{b:02x}"


def _format_pit_probability(probability: float) -> str:
    pct = round(max(0.0, min(1.0, probability)) * 100)
    return f"{pct}%"


def _render_cell_text(state: CellViewState) -> Text:
    """Formata o conteúdo visual de uma célula em duas linhas compactas."""
    revealed = state.visited or state.light_mode
    top = Text()
    bottom = Text()

    if not revealed:
        top.append("·", style="dim")
        if state.pit_probability is not None:
            style = "dim" if state.pit_is_prior else "bold white"
            bottom.append(_format_pit_probability(state.pit_probability), style=style)
        return Text.assemble(top, "\n", bottom)

    tokens: list[tuple[str, str]] = []
    if state.is_agent and state.agent_direction is not None:
        tokens.append((DIRECTION_SYMBOL[state.agent_direction], "bold bright_cyan"))
    if state.has_wumpus:
        tokens.append(("W", "bold bright_red"))
    if state.has_pit:
        tokens.append(("P", "bold magenta"))
    if state.has_gold:
        tokens.append(("★", "bold yellow"))
    if not tokens and state.is_start:
        tokens.append(("S", "bold cyan"))
    if not tokens:
        tokens.append(("·", "dim" if not state.visited else "white"))

    for idx, (symbol, style) in enumerate(tokens):
        if idx > 0:
            top.append(" ")
        top.append(symbol, style=style)

    indicators: list[tuple[str, str]] = []
    if state.has_breeze:
        indicators.append(("~", "bright_blue"))
    if state.has_stench:
        indicators.append(("!", "yellow"))

    if not state.visited and state.pit_probability is not None:
        style = "dim" if state.pit_is_prior else "bold white"
        bottom.append(_format_pit_probability(state.pit_probability), style=style)
    elif indicators:
        for idx, (symbol, style) in enumerate(indicators):
            if idx > 0:
                bottom.append(" ")
            bottom.append(symbol, style=style)

    return Text.assemble(top, "\n", bottom)


class CellWidget(Static):
    """Uma célula individual da grade, com suporte a cor de fundo dinâmica."""

    DEFAULT_CSS = """
    CellWidget {
        width: 7;
        height: 4;
        content-align: center middle;
        text-align: center;
        border: tall $panel;
        background: $surface-darken-2;
    }

    CellWidget.visited {
        background: $surface-lighten-1;
        border: tall $primary-darken-1;
    }

    CellWidget.unvisited {
        background: $surface-darken-2;
    }

    CellWidget.light-unvisited {
        background: $surface;
        border: dashed $panel-lighten-1;
    }

    CellWidget.agent-cell {
        border: heavy $accent;
    }

    CellWidget.start-cell {
        border: tall $success-darken-1;
    }
    """

    def __init__(self, position: Position, *, id: str | None = None) -> None:
        super().__init__("", id=id)
        self.position = position
        self._state = CellViewState()
        self._custom_background: str | None = None

    @property
    def custom_background(self) -> str | None:
        """Cor de fundo dinâmica atualmente aplicada (ex.: heatmap), ou None."""
        return self._custom_background

    @property
    def state(self) -> CellViewState:
        return self._state

    def set_background_color(self, color: str | None) -> None:
        """Define ou limpa a cor de fundo dinâmica da célula."""
        self._custom_background = color
        self.styles.background = color

    def update_state(self, state: CellViewState) -> None:
        """Atualiza conteúdo, classes visuais e cor de fundo da célula."""
        self._state = state
        self.set_class(state.visited, "visited")
        self.set_class(not state.visited and not state.light_mode, "unvisited")
        self.set_class(not state.visited and state.light_mode, "light-unvisited")
        self.set_class(state.is_agent, "agent-cell")
        self.set_class(state.is_start and not state.is_agent, "start-cell")
        self.set_background_color(state.heatmap_color)
        self.update(_render_cell_text(state))


class WorldGridWidget(Widget):
    """Grade N×N do Mundo de Wumpus com (0, 0) no canto inferior esquerdo."""

    DEFAULT_CSS = """
    WorldGridWidget {
        layout: grid;
        width: auto;
        height: auto;
        grid-gutter: 0;
        padding: 1;
    }
    """

    def __init__(self, size: int, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._grid_size = size
        self._cells: dict[Position, CellWidget] = {}

    @property
    def grid_size(self) -> int:
        return self._grid_size

    def compose(self) -> ComposeResult:
        # y decrescente para que (0, 0) fique no canto inferior esquerdo.
        for y in reversed(range(self._grid_size)):
            for x in range(self._grid_size):
                pos = Position(x, y)
                cell = CellWidget(pos, id=f"cell-{x}-{y}")
                self._cells[pos] = cell
                yield cell

    def on_mount(self) -> None:
        self.styles.grid_size_columns = self._grid_size
        self.styles.grid_size_rows = self._grid_size
        self.styles.width = self._grid_size * CELL_WIDTH + 2
        self.styles.height = self._grid_size * CELL_HEIGHT + 2

    def cell_at(self, position: Position) -> CellWidget:
        return self._cells[position]

    def set_cell_background(self, position: Position, color: str | None) -> None:
        """Aplica ou remove uma cor de fundo dinâmica em uma célula específica."""
        cell = self._cells.get(position)
        if cell is not None:
            cell.set_background_color(color)

    def apply_heatmap(self, risks: Mapping[Position, float] | None) -> None:
        """Aplica cores de heatmap em tempo real a partir de um mapa de probabilidades."""
        if risks is None:
            for cell in self._cells.values():
                cell.set_background_color(None)
            return

        for pos, cell in self._cells.items():
            risk = risks.get(pos)
            cell.set_background_color(risk_to_color(risk) if risk is not None else None)

    def refresh_from_env(
        self,
        env: WumpusEnvironment,
        visited: set[Position],
        known_percepts: Mapping[Position, set[Percept]],
        *,
        light_mode: bool = False,
        heatmap_colors: Mapping[Position, str] | None = None,
        pit_risks: Mapping[Position, float] | None = None,
        pit_prior: float | None = None,
    ) -> None:
        """Sincroniza todas as células da grade a partir do estado atual do ambiente."""
        layout = env.layout()
        agent_pos = env.agent_position()
        agent_dir = env.direction()
        wumpus_pos = env.wumpus_position()
        gold_visible_pos = None if env.has_gold() else layout.gold
        current_percepts = set(env.percepts())

        for pos, cell in self._cells.items():
            is_visited = pos in visited
            is_agent = pos == agent_pos

            if light_mode:
                local = set(percepts_at(layout, pos, wumpus_pos))
                has_breeze = Percept.BREEZE in local
                has_stench = Percept.STENCH in local
            elif is_agent:
                has_breeze = Percept.BREEZE in current_percepts
                has_stench = Percept.STENCH in current_percepts
            elif is_visited:
                recorded = known_percepts.get(pos, set())
                has_breeze = Percept.BREEZE in recorded
                has_stench = Percept.STENCH in recorded
            else:
                has_breeze = False
                has_stench = False

            pit_prob = pit_risks.get(pos) if pit_risks is not None else None
            is_frontier = not is_visited and any(
                Position(pos.x + dx, pos.y + dy) in visited
                for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))
            )
            pit_is_prior = (
                pit_prob is not None
                and pit_prior is not None
                and not is_visited
                and not is_frontier
                and abs(pit_prob - pit_prior) < 1e-9
            )
            cell_bg = (
                UNEXPLORED_PRIOR_COLOR
                if pit_is_prior
                else (heatmap_colors.get(pos) if heatmap_colors else None)
            )

            show_truth = light_mode or is_visited
            state = CellViewState(
                visited=is_visited,
                is_agent=is_agent,
                agent_direction=agent_dir if is_agent else None,
                has_pit=show_truth and pos in layout.pits,
                has_wumpus=(light_mode or is_agent) and wumpus_pos is not None and pos == wumpus_pos,
                has_gold=show_truth and gold_visible_pos is not None and pos == gold_visible_pos,
                has_breeze=has_breeze,
                has_stench=has_stench,
                is_start=pos == START,
                light_mode=light_mode,
                heatmap_color=cell_bg,
                pit_probability=pit_prob,
                pit_is_prior=pit_is_prior,
            )
            cell.update_state(state)
