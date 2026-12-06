"""Compatibilidade de importação para telas e aplicação da GUI."""

from src.gui.app import WumpusApp
from src.gui.screens import (
    BenchmarkMenuScreen,
    BenchmarkResultsScreen,
    ConfigurationScreen,
    DuelBenchmarkScreen,
    GameScreen,
    GeneralBenchmarkScreen,
    HomeScreen,
    ResultScreen,
)

__all__ = [
    "BenchmarkMenuScreen",
    "BenchmarkResultsScreen",
    "ConfigurationScreen",
    "DuelBenchmarkScreen",
    "GameScreen",
    "GeneralBenchmarkScreen",
    "HomeScreen",
    "ResultScreen",
    "WumpusApp",
]
