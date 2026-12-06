"""Testes da integração do agente lógico na GUI (Task 5.8)."""

import asyncio

from textual.widgets import Button, Input, RichLog, Select

from src.core.config import WorldConfig
from src.gui.app import WumpusApp
from src.gui.screens.config_screen import ConfigurationScreen
from src.gui.screens.game_screen import GameScreen
from src.gui.state import ActuatorType, GameSessionConfig, PitMode


def test_configuracao_mostra_campos_do_agente_logico_so_quando_escolhido():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            await pilot.click("#open-normal")
            assert isinstance(app.screen, ConfigurationScreen)
            logical_row = app.screen.query_one("#logical-row")
            prob_row = app.screen.query_one("#prob-row")
            assert logical_row.display is False
            assert prob_row.display is False

            app.screen.query_one("#actuator-select", Select).value = (
                ActuatorType.AGENT_LOGICAL.value
            )
            await pilot.pause()
            assert logical_row.display is True
            assert prob_row.display is False

            app.screen.query_one("#logical-engine-select", Select).value = "resolution"
            app.screen.query_one("#logical-fallback-select", Select).value = "risky"
            app.screen.query_one("#seed-input", Input).value = "7"
            app.screen.query_one("#start-game", Button).press()
            await pilot.pause(0.25)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            session = app.screen.session
            assert session.actuator is ActuatorType.AGENT_LOGICAL
            assert session.logical_engine == "resolution"
            assert session.logical_fallback == "risky"
            assert app.screen.heatmap_enabled is False

    asyncio.run(run())


def test_agente_logico_na_game_screen_registra_motor_e_explicacao():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=4, seed=42, pit_count=1, wumpus_move_every=100),
                actuator=ActuatorType.AGENT_LOGICAL,
                pit_mode=PitMode.COUNT,
                step_delay=None,
                logical_engine="dpll",
                logical_fallback="conservative",
            )
            app.start_game(session)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            game = app.screen
            assert game.heatmap_enabled is False

            log = game.query_one("#event-log", RichLog)
            initial_text = "\n".join(line.text for line in log.lines)
            assert "Motor lógico: DPLL" in initial_text
            assert "Fallback: conservative" in initial_text

            await pilot.press("space")
            await pilot.pause()

            after_text = "\n".join(line.text for line in log.lines)
            assert "↳" in after_text
            assert game.env.turns() == 1

    asyncio.run(run())
