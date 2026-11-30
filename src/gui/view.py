"""Telas e navegação da interface de terminal."""

from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label


class ConfigurationScreen(Screen[None]):
    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(classes="stage-panel"):
            yield Label("Configuração", classes="stage-title")
            yield Button(
                "Iniciar", variant="primary", action="app.switch_screen('game')"
            )
        yield Footer()


class GameScreen(Screen[None]):
    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(classes="stage-panel"):
            yield Label("Jogo", classes="stage-title")
            yield Button(
                "Encerrar partida",
                id="finish-game",
                variant="primary",
                action="app.switch_screen('result')",
            )
        yield Footer()


class ResultScreen(Screen[None]):
    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(classes="stage-panel"):
            yield Label("Resultado", classes="stage-title")
            yield Button(
                "Nova partida",
                id="new-game",
                variant="primary",
                action="app.switch_screen('configuration')",
            )
        yield Footer()


class WumpusApp(App[None]):
    TITLE = "Wumpus World Lab"
    ENABLE_COMMAND_PALETTE = False
    SCREENS = {
        "configuration": ConfigurationScreen,
        "game": GameScreen,
        "result": ResultScreen,
    }
    BINDINGS = [("q", "quit", "Sair")]
    CSS = """
    Screen {
        align: center middle;
    }

    .stage-panel {
        width: 44;
        max-width: 100%;
        height: auto;
        align: center middle;
        padding: 1 2;
        border: round $primary;
        background: $surface;
    }

    .stage-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }
    """

    def on_mount(self) -> None:
        self.push_screen("configuration")
