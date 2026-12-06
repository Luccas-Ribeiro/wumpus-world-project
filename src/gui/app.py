"""Aplicação principal Textual do Wumpus World Lab."""

from pathlib import Path

from textual.app import App

from src.gui.screens.benchmark_menu_screen import BenchmarkMenuScreen
from src.gui.screens.benchmark_results import BenchmarkResultsScreen
from src.gui.screens.benchmark_screen import (
    DuelBenchmarkScreen,
    GeneralBenchmarkScreen,
)
from src.gui.screens.config_screen import ConfigurationScreen
from src.gui.screens.game_screen import GameScreen
from src.gui.screens.home_screen import HomeScreen
from src.gui.screens.result_screen import ResultScreen
from src.gui.state import BenchmarkViewData, GameResult, GameSessionConfig
from src.simulation.benchmark_config import BenchmarkConfig


class WumpusApp(App[None]):
    """Orquestra o fluxo de telas: Início → (Modo Normal | Benchmarks)."""

    TITLE = "Wumpus World Lab"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [("q", "quit", "Sair")]

    def __init__(self, *, benchmark_root: Path | None = None) -> None:
        super().__init__()
        self._benchmark_root = benchmark_root

    def on_mount(self) -> None:
        self.push_screen(HomeScreen())

    def open_home(self) -> None:
        self.switch_screen(HomeScreen())

    def open_configuration(self, initial_config: GameSessionConfig | None = None) -> None:
        self.switch_screen(ConfigurationScreen(initial_config))

    def start_game(self, session: GameSessionConfig) -> None:
        self.switch_screen(GameScreen(session))

    def show_result(self, result: GameResult) -> None:
        self.switch_screen(ResultScreen(result))

    def open_benchmark_menu(self) -> None:
        self.switch_screen(BenchmarkMenuScreen(history_root=self._benchmark_root))

    def open_general_benchmark(self, initial_config: BenchmarkConfig | None = None) -> None:
        self.switch_screen(
            GeneralBenchmarkScreen(initial_config, save_root=self._benchmark_root)
        )

    def open_duel_benchmark(self, initial_config: BenchmarkConfig | None = None) -> None:
        self.switch_screen(
            DuelBenchmarkScreen(initial_config, save_root=self._benchmark_root)
        )

    def show_benchmark_results(self, data: BenchmarkViewData) -> None:
        self.switch_screen(BenchmarkResultsScreen(data))
