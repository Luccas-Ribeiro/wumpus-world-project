"""Compatibilidade de importação para telas e aplicação da GUI."""

from src.gui.app import WumpusApp
from src.gui.screens import ConfigurationScreen, GameScreen, ResultScreen

__all__ = ["ConfigurationScreen", "GameScreen", "ResultScreen", "WumpusApp"]
