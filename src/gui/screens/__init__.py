"""Telas da interface Textual."""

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

__all__ = [
    "BenchmarkMenuScreen",
    "BenchmarkResultsScreen",
    "ConfigurationScreen",
    "DuelBenchmarkScreen",
    "GameScreen",
    "GeneralBenchmarkScreen",
    "HomeScreen",
    "ResultScreen",
]
