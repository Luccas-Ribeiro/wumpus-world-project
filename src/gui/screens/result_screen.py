"""Tela de resultado da partida com opção de reproduzir pela mesma seed (Task 2.6)."""

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label, Static

from src.core.environment import Outcome
from src.gui.state import GameResult

OUTCOME_TITLES: dict[Outcome | None, str] = {
    Outcome.WIN: "Vitória! Você escapou com o ouro!",
    Outcome.FELL_IN_PIT: "Derrota: você caiu em um poço.",
    Outcome.EATEN_BY_WUMPUS: "Derrota: devorado pelo Wumpus.",
    Outcome.LEFT_WITHOUT_GOLD: "Você saiu da caverna sem o ouro.",
    None: "Partida encerrada manualmente.",
}


class ResultScreen(Screen[None]):
    """Exibe o desfecho, métricas da partida, seed e botão de replay."""

    DEFAULT_CSS = """
    ResultScreen {
        align: center middle;
    }

    #result-panel {
        width: 60;
        max-width: 96%;
        height: auto;
        padding: 1 2;
        border: round $primary;
        background: $surface;
    }

    .stage-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }

    #outcome-banner {
        width: 100%;
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }

    #result-summary {
        width: 100%;
        margin-bottom: 1;
    }

    .result-actions {
        width: 100%;
        height: auto;
        align: center middle;
        margin-top: 1;
    }

    .result-actions Button {
        margin: 0 1;
    }
    """

    def __init__(self, result: GameResult) -> None:
        super().__init__()
        self._result = result

    @property
    def result(self) -> GameResult:
        return self._result

    def compose(self) -> ComposeResult:
        r = self._result
        world = r.session.world
        summary = (
            f"Seed da partida: {world.seed}\n"
            f"Grade: {world.size}x{world.size}  |  Poços: {world.resolved_pit_count()}\n"
            f"Pontuação final: {r.score}\n"
            f"Turnos: {r.turns}  |  Células visitadas: {r.visited_count}\n"
            f"Ouro coletado: {'Sim' if r.has_gold else 'Não'}  |  Flecha usada: {'Sim' if r.arrows_used else 'Não'}"
        )

        yield Header()
        with Vertical(id="result-panel"):
            yield Label("Resultado", classes="stage-title")
            yield Label(OUTCOME_TITLES[r.outcome], id="outcome-banner")
            yield Static(summary, id="result-summary")
            with Horizontal(classes="result-actions"):
                yield Button("Reproduzir partida", id="replay-game", variant="success")
                yield Button("Copiar seed", id="copy-seed", variant="default")
                yield Button("Nova partida", id="new-game", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#replay-game", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "replay-game":
            self.app.start_game(self._result.session)  # type: ignore[attr-defined]
        elif event.button.id == "copy-seed":
            seed_str = str(self._result.session.world.seed)
            self.app.copy_to_clipboard(seed_str)
            self.app.notify(f"Seed {seed_str} copiada!")
        elif event.button.id == "new-game":
            self.app.open_configuration(self._result.session)  # type: ignore[attr-defined]
