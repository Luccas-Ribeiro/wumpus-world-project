"""Tela inicial do Wumpus World Lab."""

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label, Static


class HomeScreen(Screen[None]):
    """Menu principal: direciona para o modo de jogo (Iniciar) ou Benchmarks."""

    DEFAULT_CSS = """
    HomeScreen {
        align: center middle;
    }

    #home-panel {
        width: 58;
        max-width: 94%;
        height: auto;
        padding: 2 3;
        border: round $primary;
        background: $surface;
        align: center middle;
    }

    .stage-title {
        width: 100%;
        text-align: center;
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }

    #home-subtitle {
        width: 100%;
        text-align: center;
        color: $text-muted;
        margin-bottom: 2;
    }

    .home-actions {
        width: 100%;
        height: auto;
        align: center middle;
    }

    .home-actions Button {
        width: 32;
        margin: 1 0;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="home-panel"):
            yield Label("Wumpus World Lab", classes="stage-title")
            yield Static(
                "Explore o Mundo de Wumpus ou compare os motores de inferência em lote.",
                id="home-subtitle",
            )
            with Vertical(classes="home-actions"):
                yield Button("Iniciar", id="open-normal", variant="primary")
                yield Button("Benchmarks", id="open-benchmarks", variant="default")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#open-normal", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "open-normal":
            self.app.open_configuration()  # type: ignore[attr-defined]
        elif event.button.id == "open-benchmarks":
            self.app.open_benchmark_menu()  # type: ignore[attr-defined]
