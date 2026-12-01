"""Aplicação principal Textual do Wumpus World Lab."""

from textual.app import App

from src.gui.screens.config_screen import ConfigurationScreen
from src.gui.screens.game_screen import GameScreen
from src.gui.screens.result_screen import ResultScreen
from src.gui.state import GameResult, GameSessionConfig


class WumpusApp(App[None]):
    """Orquestra o fluxo de telas: Configuração → Jogo → Resultado."""

    TITLE = "Wumpus World Lab"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [("q", "quit", "Sair")]

    def on_mount(self) -> None:
        self.push_screen(ConfigurationScreen())

    def open_configuration(self, initial_config: GameSessionConfig | None = None) -> None:
        self.switch_screen(ConfigurationScreen(initial_config))

    def start_game(self, session: GameSessionConfig) -> None:
        self.switch_screen(GameScreen(session))

    def show_result(self, result: GameResult) -> None:
        self.switch_screen(ResultScreen(result))
