"""Testes da integração do agente probabilístico e do heatmap na GUI (Tasks 6.8 e 6.9)."""

import asyncio

from textual.widgets import Button, Input, RichLog, Select

from src.core.config import WorldConfig
from src.core.environment import Outcome
from src.core.models import Position
from src.gui.app import WumpusApp
from src.gui.screens.config_screen import ConfigurationScreen
from src.gui.screens.game_screen import GameScreen
from src.gui.screens.result_screen import ResultScreen
from src.gui.state import ActuatorType, GameSessionConfig, PitMode
from src.gui.widgets.world_grid import UNEXPLORED_PRIOR_COLOR, WorldGridWidget


def _backgrounds(game: GameScreen) -> list[str | None]:
    grid = game.query_one("#world-grid", WorldGridWidget)
    size = game.session.world.size
    return [
        grid.cell_at(Position(x, y)).custom_background for y in range(size) for x in range(size)
    ]


def test_heatmap_ligado_so_para_o_agente_probabilistico():
    async def run(actuator: ActuatorType):
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=5, seed=21, pit_count=2, wumpus_move_every=100),
                actuator=actuator,
                pit_mode=PitMode.COUNT,
                step_delay=None,
            )
            app.start_game(session)
            await pilot.pause()
            game = app.screen
            assert isinstance(game, GameScreen)
            enabled = game.heatmap_enabled
            before = _backgrounds(game)
            grid = game.query_one("#world-grid", WorldGridWidget)
            far_cell = grid.cell_at(Position(4, 4))
            far_prob = far_cell.state.pit_probability
            far_bg = far_cell.custom_background
            far_text = str(far_cell.content)

            await pilot.press("space")
            await pilot.pause()
            after = _backgrounds(game) if isinstance(app.screen, GameScreen) else None
            return enabled, before, after, far_prob, far_bg, far_text

    enabled, before, after, far_prob, far_bg, far_text = asyncio.run(
        run(ActuatorType.AGENT_PROBABILISTIC)
    )
    assert enabled is True
    assert all(color is not None for color in before)  # o prior já colore a grade toda
    assert far_prob is not None
    assert far_bg == UNEXPLORED_PRIOR_COLOR
    assert "%" in far_text
    assert after is None or all(color is not None for color in after)

    enabled, before, after, far_prob, far_bg, far_text = asyncio.run(
        run(ActuatorType.AGENT_RANDOM)
    )
    assert enabled is False
    assert all(color is None for color in before)
    assert far_prob is None
    assert "%" not in far_text


def test_heatmap_muda_conforme_o_agente_aprende():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=5, seed=21, pit_count=2, wumpus_move_every=100),
                actuator=ActuatorType.AGENT_PROBABILISTIC,
                pit_mode=PitMode.COUNT,
                step_delay=None,
            )
            app.start_game(session)
            await pilot.pause()
            game = app.screen
            initial = _backgrounds(game)
            for _ in range(4):
                if not isinstance(app.screen, GameScreen):
                    return initial, None
                await pilot.press("space")
                await pilot.pause()
            return initial, _backgrounds(game)

    initial, later = asyncio.run(run())
    assert later is None or later != initial


def test_configuracao_mostra_campos_do_agente_probabilistico_so_quando_escolhido():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            await pilot.click("#open-normal")
            assert isinstance(app.screen, ConfigurationScreen)
            row = app.screen.query_one("#prob-row")
            assert row.display is False

            app.screen.query_one("#actuator-select", Select).value = (
                ActuatorType.AGENT_PROBABILISTIC.value
            )
            await pilot.pause()
            assert row.display is True

            app.screen.query_one("#prob-engine-select", Select).value = "enumeration"
            app.screen.query_one("#risk-threshold-input", Input).value = "0.2"
            app.screen.query_one("#seed-input", Input).value = "7"
            # Com a linha extra de campos, o botão pode ficar abaixo da área visível
            # (o painel rola), então aciona o botão direto em vez de clicar na tela.
            app.screen.query_one("#start-game", Button).press()
            await pilot.pause(0.25)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            session = app.screen.session
            assert session.actuator is ActuatorType.AGENT_PROBABILISTIC
            assert session.prob_engine == "enumeration"
            assert session.risk_threshold == 0.2
            assert app.screen.heatmap_enabled is True

    asyncio.run(run())


def test_percepcao_inicial_atualiza_heatmap_e_mantem_tela_ao_sair():
    async def run():
        app = WumpusApp()
        async with app.run_test(size=(110, 36)) as pilot:
            session = GameSessionConfig(
                world=WorldConfig(size=4, seed=1792275158),
                actuator=ActuatorType.AGENT_PROBABILISTIC,
                step_delay=None,
            )
            app.start_game(session)
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            game = app.screen
            grid = game.query_one("#world-grid", WorldGridWidget)

            # Antes do primeiro passo, a brisa em (0, 0) já atualiza o risco de (1, 0) e (0, 1).
            for adj in (Position(1, 0), Position(0, 1)):
                cell = grid.cell_at(adj)
                assert cell.state.pit_is_prior is False
                assert cell.state.pit_probability is not None
                assert cell.state.pit_probability > 0.5
                assert cell.custom_background != UNEXPLORED_PRIOR_COLOR
                assert "56%" in str(cell.content)

            # Ao avançar 1 passo, o agente sai da caverna mas a GameScreen permanece visível.
            await pilot.press("space")
            await pilot.pause()

            assert isinstance(app.screen, GameScreen)
            assert game.env.is_over() is True
            assert game.env.outcome() is Outcome.LEFT_WITHOUT_GOLD
            finish_btn = game.query_one("#finish-game", Button)
            assert str(finish_btn.label) == "Ver resultado"
            log_text = "\n".join(line.text for line in game.query_one("#event-log", RichLog).lines)
            assert "Nenhuma célula com risco" in log_text

            # Só ao acionar "Ver resultado" navega para ResultScreen.
            await pilot.click("#finish-game")
            assert isinstance(app.screen, ResultScreen)
            assert app.screen.result.outcome is Outcome.LEFT_WITHOUT_GOLD

    asyncio.run(run())
