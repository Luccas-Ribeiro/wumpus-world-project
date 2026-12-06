"""Testes do modo agente passo a passo e automático (Task 2.5)."""

import asyncio

from textual.widgets import Input, Label, RichLog, Select

from src.core.config import WorldConfig
from src.gui.app import WumpusApp
from src.gui.screens.config_screen import ConfigurationScreen
from src.gui.screens.game_screen import GameScreen
from src.gui.state import ActuatorType, GameSessionConfig, PitMode


def test_configuracao_modo_agente_passo_a_passo_e_velocidade():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            await pilot.click("#open-normal")
            # Velocidade inválida (negativa, NaN e inf) exibe erro.
            app.screen.query_one("#actuator-select", Select).value = ActuatorType.AGENT_RANDOM.value
            for invalid_speed in ("-0.5", "nan", "inf"):
                app.screen.query_one("#speed-input", Input).value = invalid_speed
                await pilot.click("#start-game")
                await pilot.pause(0.25)
                assert isinstance(app.screen, ConfigurationScreen)
                assert "Velocidade" in str(app.screen.query_one("#config-error", Label).content)

            # Velocidade vazia -> padrão passo a passo (step_delay=None).
            app.screen.query_one("#speed-input", Input).value = ""
            app.screen.query_one("#seed-input", Input).value = "42"
            await pilot.click("#start-game")
            await pilot.pause(0.25)
            assert isinstance(app.screen, GameScreen)
            assert app.screen.is_agent_mode is True
            assert app.screen.step_delay is None
            assert app.screen.auto_running is False

    asyncio.run(run())


def test_modo_agente_passo_a_passo_com_espaco_e_richlog():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=5, seed=101, pit_count=0, wumpus_move_every=100),
                actuator=ActuatorType.AGENT_RANDOM,
                pit_mode=PitMode.COUNT,
                step_delay=None,
            )
            app.start_game(session)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            game = app.screen
            log = game.query_one("#event-log", RichLog)
            initial_lines = len(log.lines)

            # Controles humanos e ajuste de velocidade não atuam no modo passo a passo.
            await pilot.press("d", "up", "f", "e", "g", "plus", "minus")
            assert game.env.turns() == 0
            assert game.step_delay is None
            assert game.auto_running is False

            # Espaço avança exatamente 1 passo por vez.
            await pilot.press("space")
            if isinstance(app.screen, GameScreen):
                assert game.env.turns() == 1
                assert len(log.lines) > initial_lines

                lines_after_1 = len(log.lines)
                await pilot.press("space")
                if isinstance(app.screen, GameScreen):
                    assert game.env.turns() == 2
                    assert len(log.lines) > lines_after_1

    asyncio.run(run())


def test_modo_agente_automatico_pausa_e_retoma_com_espaco():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            # Seed escolhida com 0 poços para o agente poder executar vários turnos.
            session = GameSessionConfig(
                world=WorldConfig(size=6, seed=12, pit_count=0, wumpus_move_every=100),
                actuator=ActuatorType.AGENT_RANDOM,
                pit_mode=PitMode.COUNT,
                step_delay=0.05,
            )
            app.start_game(session)
            await pilot.pause(0.22)

            if not isinstance(app.screen, GameScreen):
                # Se o agente aleatório saiu em (0, 0) muito cedo, o auto-mode funcionou e encerrou.
                return

            game = app.screen
            assert game.auto_running is True
            assert game.env.turns() >= 1

            # Espaço pausa a execução automática.
            await pilot.press("space")
            assert game.auto_running is False
            paused_turns = game.env.turns()
            await pilot.pause(0.15)
            assert game.env.turns() == paused_turns

            # Espaço retoma a execução automática.
            await pilot.press("space")
            assert game.auto_running is True

    asyncio.run(run())


def test_modo_claro_nao_altera_sequencia_de_acoes_do_agente():
    async def run_episode(toggle_light: bool):
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=5, seed=77, pit_count=1, wumpus_move_every=5),
                actuator=ActuatorType.AGENT_RANDOM,
                pit_mode=PitMode.COUNT,
                step_delay=None,
            )
            app.start_game(session)
            await pilot.pause()

            if toggle_light:
                await pilot.press("l")
                assert app.screen.light_mode is True

            for _ in range(3):
                if not isinstance(app.screen, GameScreen):
                    break
                await pilot.press("space")

            if isinstance(app.screen, GameScreen):
                return (
                    "running",
                    app.screen.env.agent_position(),
                    app.screen.env.direction(),
                    app.screen.env.score(),
                    app.screen.env.turns(),
                )
            return ("finished", app.screen.result.outcome, app.screen.result.score, app.screen.result.turns)

    dark_run = asyncio.run(run_episode(toggle_light=False))
    light_run = asyncio.run(run_episode(toggle_light=True))
    assert dark_run == light_run
